"""Painel de atividade e desempenho das sessões de resolução."""
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st

from models.question import DIFICULDADES
from services.question_service import QuestionService
from services.solve_service import CONFIANCAS
from services.statistics_demo import gerar_demonstracao, seis_meses_antes
from services.statistics_service import StatisticsService, agregar_periodo, por_dia_da_semana
from services.subject_service import SubjectService
from ui.contexto import servicos
from ui.filtros import filtros_questoes
from ui.formatacao import resumo
from ui.graficos_estatisticas import DIAS, calendario, evolucao, ritmo_semanal, rosca

st.title("Estatísticas de estudo")


@st.cache_resource(max_entries=1, show_spinner="Preparando seis meses de estudo fictício…")
def demonstracao(fim):
    # Mantém a pasta viva enquanto o banco está em cache; nada vai para o banco pessoal.
    pasta = TemporaryDirectory(prefix="banco_questoes_demo_")
    caminho = Path(pasta.name) / "demo.db"
    db = gerar_demonstracao(caminho, fim)
    return pasta, QuestionService(db, caminho.parent), SubjectService(db)


def percentual(valor):
    return "—" if valor is None else f"{100 * valor:.1f}%".replace(".", ",")


def tabela(contagens, nomes):
    return [
        {"Nome": nomes.get(ident, "—"), "Respostas": v.respondidas,
         "Corrigidas": v.corrigidas, "Acertos": v.acertos, "Erros": v.erros,
         "Taxa de acerto": 100 * v.taxa if v.taxa is not None else None,
         "Tempo médio (s)": v.segundos / v.respondidas}
        for ident, v in sorted(contagens.items(), key=lambda item: (-item[1].respondidas,
                                                                   nomes.get(item[0], "")))
    ]


hoje = date.today()
demo = st.toggle("Mostrar demonstração de seis meses")
if demo:
    st.info("Dados simulados · Uma matéria por dia de estudo, com pausas, volume variável e melhora gradual. "
            "Seu banco pessoal permanece separado.")
    _, questoes, assuntos = demonstracao(hoje)
    fonte = "demo"
else:
    sv = servicos()
    questoes, assuntos = sv.questoes, sv.assuntos
    fonte = "real"

col_periodo, col_modo = st.columns(2)
janela = col_periodo.selectbox("Período", ("Últimos 6 meses", "Últimos 30 dias", "Últimos 90 dias",
                                          "Últimos 12 meses", "Personalizado"), key=f"stats_periodo_{fonte}")
modos = {"Sem consulta": "sem_consulta", "Com consulta": "com_consulta", "Todos os modos": None}
modo = col_modo.selectbox("Modo de resolução", list(modos), key=f"stats_modo_{fonte}")
inicio, fim = seis_meses_antes(hoje) + timedelta(days=1), hoje
if janela == "Últimos 30 dias":
    inicio = hoje - timedelta(days=29)
elif janela == "Últimos 90 dias":
    inicio = hoje - timedelta(days=89)
elif janela == "Últimos 12 meses":
    inicio = seis_meses_antes(seis_meses_antes(hoje)) + timedelta(days=1)
elif janela == "Personalizado":
    periodo = st.date_input("De / até", (inicio, fim), max_value=hoje, format="DD/MM/YYYY",
                            key=f"stats_datas_{fonte}")
    if len(periodo) != 2:
        st.caption("Selecione as duas datas para ver os resultados.")
        st.stop()
    inicio, fim = periodo
    if (fim - inicio).days > 1095:
        st.info("Selecione um intervalo de até três anos.")
        st.stop()

filtro = filtros_questoes(questoes, assuntos, f"stats_{fonte}", historico=True)
painel = StatisticsService(questoes).painel(filtro, inicio, fim, modos[modo])
total = painel.total
if not total.respondidas:
    st.info("Nenhuma tentativa neste recorte. Ajuste os filtros ou ative a demonstração.")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Respostas", total.respondidas,
          help=f"{painel.unicas} questões diferentes em {painel.sessoes} sessões.")
c2.metric("Taxa de acerto", percentual(total.taxa), help=f"{total.acertos} de {total.corrigidas} objetivas corrigidas.")
c3.metric("Dias de estudo", len(painel.dias), help=f"Melhor sequência: {painel.melhor_sequencia} dias seguidos.")
c4.metric("Tempo de resolução", f"{painel.minutos / 60:.1f} h".replace(".", ",")
          if painel.minutos >= 60 else f"{painel.minutos:.0f} min")
st.caption("Cada resposta conta como uma tentativa, inclusive repetições. "
           "A taxa usa apenas questões objetivas corrigidas."
           + (f" Há {total.pendentes} respostas de sessões sem consulta que ainda não foram finalizadas."
              if total.pendentes else ""))

rotulos_materias = {d.id: d.nome for d in assuntos.arvore()}
rotulos_assuntos = assuntos.rotulos_assuntos()


def mostrar_visao():
    st.subheader("Atividade diária")
    st.caption("Cada quadrado é um dia. Quanto mais brilhante, mais respostas. "
               "A escala se ajusta ao recorte e os picos não comprimem as faixas normais.")
    calendario(painel.dias, inicio, fim)

    st.subheader("Composição das respostas")
    esquerda, direita = st.columns(2)
    with esquerda:
        st.markdown("**Por resultado**")
        rosca([
            ("Acertos", total.acertos), ("Erros", total.erros),
            ("Discursivas", total.respondidas - total.corrigidas - total.pendentes),
            ("Aguardando correção", total.pendentes),
        ], cores={"Acertos": "#49c48c", "Erros": "#ee777b", "Discursivas": "#92a6d5",
                   "Aguardando correção": "#eab95c"}, chave="rosca_resultados")
    with direita:
        st.markdown("**Por matéria**")
        volumes = sorted(((rotulos_materias.get(d, "Sem matéria"), n)
                          for d, n in painel.volume_por_materia.items()), key=lambda t: (-t[1], t[0]))
        if len(volumes) > 7:
            volumes = volumes[:6] + [("Demais matérias", sum(v for _, v in volumes[6:]))]
        rosca(volumes, chave="rosca_materias")
    st.caption("Passe o mouse sobre as fatias para ver a quantidade e a parcela. "
               "Na divisão por matéria, cada resposta conta uma vez, na primeira matéria vinculada "
               "dentro do filtro.")


def mostrar_tabela(v, nomes):
    if v:
        st.dataframe(tabela(v, nomes), hide_index=True, use_container_width=True,
                     column_config={"Taxa de acerto": st.column_config.NumberColumn(format="%.1f%%"),
                                    "Tempo médio (s)": st.column_config.NumberColumn(format="%.0f")})
    else:
        st.caption("Sem dados para este recorte.")

def explorar_banco():
    with st.expander("Explorar questões no banco"):
        opcoes = sorted(painel.materias, key=rotulos_materias.get)
        did = st.selectbox("Matéria", opcoes, format_func=rotulos_materias.get)
        arvore = next(d for d in assuntos.arvore() if d.id == did)
        possiveis = [item.id for a in arvore.assuntos for item in [a, *a.filhos]
                     if item.id in painel.assuntos]
        aid = st.selectbox("Assunto", [None] + possiveis,
                           format_func=lambda a: rotulos_assuntos.get(a, "Todos"))
        if st.button("Abrir no banco de questões"):
            st.session_state["_filtro_banco_estatisticas"] = replace(
                filtro, disciplina_id=did, assunto_ids=[aid] if aid else
                filtro.assunto_ids if did == filtro.disciplina_id else [],
            )
            st.switch_page("pages/questions.py")


def mostrar_comparacao_periodos():
    if (fim - inicio).days < 59:
        return
    recentes = [c for d, c in painel.dias.items() if d > fim - timedelta(days=30)]
    anteriores = [c for d, c in painel.dias.items()
                  if fim - timedelta(days=60) < d <= fim - timedelta(days=30)]
    n_rec = sum(c.corrigidas for c in recentes)
    n_ant = sum(c.corrigidas for c in anteriores)
    if min(n_rec, n_ant) >= 20:
        atual = sum(c.acertos for c in recentes) / n_rec
        anterior = sum(c.acertos for c in anteriores) / n_ant
        pontos = f"{(atual - anterior) * 100:+.1f}".replace(".", ",")
        st.write(f"**Últimos 30 dias do recorte:** {percentual(atual)} de acerto em {n_rec} objetivas, "
                 f"ante {percentual(anterior)} em {n_ant} no período anterior ({pontos} p.p.).")


def mostrar_desempenho():
    st.subheader("Evolução do desempenho")
    frequencia = st.radio("Agrupar por", ("Semanal", "Mensal"), horizontal=True,
                           index=int((fim - inicio).days > 120), key=f"stats_evolucao_{fonte}")
    evolucao(agregar_periodo(painel.dias, inicio, fim, frequencia), frequencia == "Mensal")
    st.caption("Compare a taxa com o volume logo abaixo. Períodos sem objetivas corrigidas ficam sem ponto.")
    mostrar_comparacao_periodos()

    st.subheader("Onde você acerta e erra")
    tab_m, tab_a, tab_d, tab_c, tab_q = st.tabs(("Matérias", "Assuntos", "Dificuldade", "Confiança", "Questões"))
    with tab_m:
        mostrar_tabela(painel.materias, rotulos_materias)
    with tab_a:
        mostrar_tabela(painel.assuntos, rotulos_assuntos)
    with tab_d:
        mostrar_tabela(painel.dificuldades, DIFICULDADES)
    with tab_c:
        mostrar_tabela(painel.confiancas, {**CONFIANCAS, "nao_informada": "Não informada"})
        st.caption("Compare a confiança que você declarou na hora de responder com a taxa de acerto.")
    with tab_q:
        mostrar_tabela_questoes()
    st.caption("Matéria, assunto e dificuldade vêm do cadastro atual. Uma questão com vários vínculos "
               "pode aparecer em mais de uma linha, mas só conta uma vez no total.")
    if not demo and painel.materias:
        explorar_banco()


def mostrar_tabela_questoes():
    linhas = [
        {"ID": qid, "Questão": resumo(v.enunciado, 120), "Tentativas": v.respondidas,
         "Acertos": v.acertos, "Erros": v.erros,
         "Taxa de acerto": 100 * v.taxa if v.taxa is not None else None,
         "Última correção": "—" if v.ultima is None else "Acerto" if v.ultima else "Erro"}
        for qid, v in sorted(painel.por_questao.items(), key=lambda item: (-item[1].respondidas, item[0]))
    ]
    st.caption("Os números usam o período, o modo e os filtros do painel. A ficha no banco mostra todo o histórico.")
    evento = st.dataframe(linhas, hide_index=True, use_container_width=True,
                          column_config={"Taxa de acerto": st.column_config.NumberColumn(format="%.1f%%")},
                          on_select="ignore" if demo else "rerun", selection_mode="single-row",
                          key=f"stats_por_questao_{fonte}")
    if not demo:
        selecao = evento.selection.rows
        if selecao and selecao[0] < len(linhas):
            qid = linhas[selecao[0]]["ID"]
            if st.button(f"Abrir tentativas da questão #{qid}"):
                st.session_state["_filtro_banco_estatisticas"] = replace(filtro, questao_id=qid)
                st.switch_page("pages/questions.py")


def mostrar_habitos():
    st.subheader("Ritmo por dia da semana")
    ritmo_semanal(por_dia_da_semana(painel.dias, inicio, fim))
    st.caption("A média inclui dias sem respostas. Passe o mouse para ver quantos dias você estudou.")
    dias_recorte = (fim - inicio).days + 1
    a, b, c, d = st.columns(4)
    a.metric("Dias com respostas", f"{len(painel.dias)}/{dias_recorte}")
    b.metric("Melhor sequência", f"{painel.melhor_sequencia} dias")
    c.metric("Respostas por dia ativo", f"{total.respondidas / len(painel.dias):.1f}".replace(".", ","))
    d.metric("Questões diferentes", painel.unicas)
    pico = max(painel.dias, key=lambda dia: (painel.dias[dia].respondidas, dia))
    st.caption(f"Dia de maior volume: {pico:%d/%m/%Y}, com {painel.dias[pico].respondidas} respostas.")


def mostrar_revisao():
    st.subheader("Primeira e última tentativa")
    repetidas = [v for v in painel.por_questao.values() if v.corrigidas >= 2]
    if repetidas:
        primeira = sum(v.primeira for v in repetidas) / len(repetidas)
        ultima = sum(v.ultima for v in repetidas) / len(repetidas)
        a, b, c = st.columns(3)
        a.metric("Questões repetidas", len(repetidas))
        b.metric("Acerto na primeira", percentual(primeira))
        c.metric("Acerto na última", percentual(ultima))
        st.write(f"**Errou e depois acertou:** {sum(not v.primeira and v.ultima for v in repetidas)}. "
                 f"**Acertou e depois errou:** {sum(v.primeira and not v.ultima for v in repetidas)}.")
        st.caption("Compara as mesmas questões, usando a primeira e a última resposta objetiva corrigida "
                   "dentro do recorte. Repetir uma questão pode favorecer a memorização.")
    else:
        st.info("A comparação aparece quando uma mesma questão tem duas respostas objetivas corrigidas no recorte.")

    st.subheader("Prioridades de revisão")
    fracos = sorted(((a, c) for a, c in painel.assuntos.items() if c.corrigidas >= 10 and c.erros),
                    key=lambda x: (-x[1].erros, x[1].taxa))
    if fracos:
        st.markdown("**Assuntos com mais erros** · Amostra mínima de 10 objetivas corrigidas")
        for aid, v in fracos[:3]:
            st.write(f"{rotulos_assuntos.get(aid, '—')}: {v.erros} erros em {v.corrigidas} objetivas "
                     f"({percentual(v.taxa)} de acerto).")
    repeticao_erros = sorted(((qid, v) for qid, v in painel.por_questao.items() if v.erros >= 2),
                            key=lambda item: (bool(item[1].ultima), -item[1].erros, item[0]))
    if repeticao_erros:
        st.markdown("**Questões com erros recorrentes**")
        st.caption("Mostra até 15 questões com dois ou mais erros, começando pelas que você errou na última tentativa.")
        st.dataframe([
            {"ID": qid, "Questão": resumo(v.enunciado, 100), "Erros": v.erros, "Corrigidas": v.corrigidas,
             "Última": "Acerto" if v.ultima else "Erro"}
            for qid, v in repeticao_erros[:15]
        ], hide_index=True, use_container_width=True)
    if not (fracos or repeticao_erros):
        st.caption("Ainda não há erros suficientes neste recorte para destacar uma prioridade.")


visao, desempenho, habitos, revisao = st.tabs(("Visão geral", "Desempenho", "Hábitos", "Para revisar"))
with visao:
    mostrar_visao()
with desempenho:
    mostrar_desempenho()
with habitos:
    mostrar_habitos()
with revisao:
    mostrar_revisao()
