"""Resolução e histórico de sessões."""
import re
from time import monotonic

import streamlit as st

from models.question import letras
from services.erros import ErroNegocio
from services.solve_service import CONFIANCAS, MODOS
from ui.componentes import mostrar_questao
from ui.contexto import servicos
from ui.formatacao import data_br, resumo

sv = servicos()
resolver = sv.resolucao
ss = st.session_state
st.title("Resolver questões")
if "_msg_resolucao" in ss:
    st.success(ss.pop("_msg_resolucao"))


def resposta_legivel(resposta):
    return {"V": "Verdadeiro", "F": "Falso"}.get(resposta, resposta)


def mostrar_correcao(t):
    if t["disciplina"]:
        st.header(t["disciplina"].upper())
    st.caption(f'Questão {t["ordem"]} · Banco #{t["questao_original"]}')
    st.markdown(t["enunciado"])
    if t["correta"] is None:
        st.info("Questão discursiva: compare sua resposta com o material disponível.")
    elif t["correta"]:
        st.success("Resposta correta")
    else:
        st.error("Resposta incorreta")
    resposta = t["resposta_exibida"]
    gabarito = t["gabarito_na_epoca_exibida"]
    if t["alternativas"] and t["correta"] is not None:
        for letra, alternativa in zip(letras(len(t["alternativas"])), t["alternativas"]):
            texto = f"**{letra})** {alternativa}"
            if letra == gabarito:
                sufixo = " · Sua resposta" if letra == resposta else ""
                st.success(f"{texto}\n\n**Alternativa correta{sufixo}**")
            elif letra == resposta:
                st.error(f"{texto}\n\n**Sua resposta**")
            else:
                st.markdown(texto)
        if gabarito not in letras(len(t["alternativas"])):
            st.write("Gabarito registrado:", gabarito)
    elif t["correta"] is not None:
        st.write("Sua resposta:", resposta_legivel(resposta))
        st.write("Gabarito:", resposta_legivel(gabarito))
    else:
        st.write("Sua resposta:", resposta)
        if gabarito:
            st.write("Resposta-modelo:", gabarito)
    if t["comentario_na_epoca"]:
        st.markdown("**Explicação**")
        st.markdown(t["comentario_na_epoca"])
    detalhes = [f'{t["tempo_segundos"]} s']
    if t["confianca"]:
        detalhes.append("Confiança: " + CONFIANCAS[t["confianca"]])
    st.caption(" · ".join(detalhes))
    if t["observacao"]:
        st.write("Sua observação:", t["observacao"])


def abrir(sid):
    ss["resolucao_sid"] = sid
    st.rerun()


def mostrar_mapa(resultados, sid):
    st.html("""
        <style>
        .st-key-grade_respostas [data-testid="stButton"] button {
            box-sizing: border-box;
            height: 5.25rem;
            min-height: 5.25rem;
            justify-content: flex-start;
            padding: .5rem .75rem;
            text-align: left;
        }
        .st-key-grade_respostas [data-testid="stButton"] button p {
            display: -webkit-box;
            -webkit-box-orient: vertical;
            -webkit-line-clamp: 3;
            overflow: hidden;
            overflow-wrap: anywhere;
            line-height: 1.25;
            text-align: left;
        }
        </style>
    """)
    with st.container(key="grade_respostas"):
        selecionada = mostrar_grade(resultados, sid)
    if selecionada is not None:
        t = next(t for t in resultados if t["ordem"] == selecionada)
        with st.container(border=True):
            mostrar_correcao(t)


def mostrar_grade(resultados, sid):
    status = {1: ("🟩", "Acerto"), 0: ("🟥", "Erro"), None: ("⬜", "Discursiva")}
    st.subheader("Mapa de respostas")
    st.caption("🟩 Acerto · 🟥 Erro · ⬜ Discursiva. Escolha uma questão para ver a correção.")
    chave = f"_resultado_selecionado_{sid}"
    selecionada = ss.get(chave)
    materias = {}
    for t in resultados:
        materias.setdefault(t["disciplina"] or "Sem matéria", []).append(t)
    largura_grade = min(5, (max(map(len, materias.values())) + 1) // 2)
    for materia, questoes in materias.items():
        st.markdown("**" + re.escape(materia).replace(r"\ ", " ") + "**")
        por_bloco = 2 * largura_grade
        for inicio in range(0, len(questoes), por_bloco):
            bloco = questoes[inicio:inicio + por_bloco]
            colunas = st.columns(largura_grade)
            for indice, coluna in enumerate(colunas):
                for t in bloco[2 * indice:2 * indice + 2]:
                    icone, rotulo = status[t["correta"]]
                    ordem = t["ordem"]
                    trecho = resumo(t["enunciado"], 65)
                    trecho = re.sub(r"([\\`*_\[\]<>])", r"\\\1", trecho)
                    if coluna.button(f"{icone} **{ordem}** · {trecho}",
                                     key=f"resultado_{sid}_{ordem}",
                                     help=f"Questão {ordem} · {rotulo}",
                                     use_container_width=True):
                        selecionada = ss[chave] = ordem
    return selecionada


sessoes = resolver.listar()
sessao = next((s for s in sessoes if s["id"] == ss.get("resolucao_sid")), None)
if not sessao:
    disciplinas = {d.id: d.nome for d in sv.assuntos.arvore()}
    with st.form("nova_sessao"):
        modo = st.radio("Modo", list(MODOS), format_func=MODOS.get)
        st.caption("Com consulta: correção após cada resposta, com opção de editar a questão. "
                   "Sem consulta: correção só depois de concluir a sessão.")
        selecao = st.multiselect("Disciplinas (vazio = todas)", list(disciplinas),
                                 format_func=disciplinas.get)
        st.caption("As questões são sorteadas e distribuídas entre as matérias com questões disponíveis.")
        quantidade = st.number_input("Quantidade de questões", min_value=1, value=1, step=1)
        embaralhar = st.checkbox("Embaralhar questões e alternativas",
                                 help="Muda a ordem das questões e das alternativas de múltipla escolha nesta sessão.")
        if st.form_submit_button("Iniciar sessão", type="primary"):
            try:
                sid = resolver.iniciar(modo, selecao, quantidade, embaralhar=embaralhar)
            except ErroNegocio as erro:
                st.error(str(erro))
            else:
                abrir(sid)

    st.subheader("Histórico de sessões")
    if not sessoes:
        st.caption("Nenhuma sessão iniciada.")
    for s in sessoes:
        texto, acao = st.columns([4, 1])
        estado = "Concluída" if s["finalizada_em"] else "Em andamento"
        texto.write(f'#{s["id"]} · {MODOS[s["modo"]]} · {data_br(s["iniciada_em"], True)}  '
                    f'\n{estado} · {s["respondidas"]}/{s["total"]} respondidas')
        if acao.button("Ver resultado" if s["finalizada_em"] else "Retomar", key=f'abrir_{s["id"]}'):
            abrir(s["id"])
    st.stop()

sid = sessao["id"]
if st.button("Voltar ao histórico"):
    ss.pop("resolucao_sid", None)
    ss.pop("_relogio_resolucao", None)
    st.rerun()
st.subheader(f'Sessão #{sid} · {MODOS[sessao["modo"]]}')
st.progress(sessao["respondidas"] / sessao["total"],
            text=f'{sessao["respondidas"]}/{sessao["total"]} respondidas')

if sessao["finalizada_em"]:
    resultados = resolver.resultados(sid)
    objetivas = [t["correta"] for t in resultados if t["correta"] is not None]
    if objetivas:
        st.write(f"**Acertos nas objetivas: {sum(objetivas)}/{len(objetivas)}**")
    if len(objetivas) < len(resultados):
        st.caption("Questões discursivas não entram na contagem de acertos.")
    if resultados:
        mostrar_mapa(resultados, sid)
    st.stop()

if sessao["modo"] == "sem_consulta":
    st.caption("O gabarito e os comentários ficam ocultos até você finalizar.")
elif sessao["respondidas"]:
    chave = (sid, sessao["respondidas"])
    if ss.get("_correcao_avancada") != chave:
        ultima = resolver.resultados(sid)[-1]
        mostrar_correcao(ultima)
        if st.button("Editar questão"):
            ss["editar_questao_id"] = ultima["questao_id"]
            ss["_voltar_resolucao"] = True
            st.switch_page("pages/add_question.py")
        if sessao["respondidas"] < sessao["total"]:
            if st.button("Próxima questão", type="primary"):
                ss["_correcao_avancada"] = chave
                st.rerun()
            st.stop()

item = resolver.proxima(sid)
if not item:
    if st.button("Finalizar sessão", type="primary"):
        resolver.finalizar(sid)
        st.rerun()
    st.stop()

ordem, q, disciplina = item
chave = f"{sid}_{ordem}"
if ss.get("_relogio_resolucao", (None,))[0] != chave:
    ss["_relogio_resolucao"] = (chave, monotonic())
if disciplina:
    st.header(disciplina.upper())
st.markdown(f"**Questão {ordem} de {sessao['total']}**")
mostrar_questao(q, {}, sv, mostrar_gabarito=False, mostrar_metadados=False)
with st.form("resposta_" + chave):
    if q.tipo == "discursiva":
        resposta = st.text_area("Sua resposta", key="texto_" + chave)
    else:
        opcoes = letras(len(q.alternativas)) if q.tipo == "multipla_escolha" else ["V", "F"]
        resposta = st.radio("Sua resposta", opcoes, index=None,
                            format_func=resposta_legivel if q.tipo == "verdadeiro_falso" else str,
                            key="opcao_" + chave)
    confianca = st.selectbox("Confiança (opcional)", list(CONFIANCAS), index=None,
                             format_func=CONFIANCAS.get, key="confianca_" + chave)
    observacao = st.text_input("Observação (opcional)", key="obs_" + chave)
    if st.form_submit_button("Confirmar resposta", type="primary"):
        try:
            resolver.responder(sid, ordem, resposta or "",
                               int(monotonic() - ss["_relogio_resolucao"][1]), confianca, observacao)
        except ErroNegocio as erro:
            st.error(str(erro))
        else:
            ss.pop("_relogio_resolucao", None)
            st.rerun()
