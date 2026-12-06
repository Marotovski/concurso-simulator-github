"""Banco de questões: busca, filtros e consulta."""
import math

import streamlit as st

from models.question import DIFICULDADES
from services.erros import ErroNegocio
from services.solve_service import CONFIANCAS, MODOS
from services.statistics_service import StatisticsService
from ui.componentes import mostrar_comparacao, mostrar_questao
from ui.contexto import servicos
from ui.formatacao import data_br, resumo
from ui.filtros import filtros_questoes

sv = servicos()
estatisticas = StatisticsService(sv.questoes)
POR_PAGINA = 20
TENTATIVAS_POR_PAGINA = 15


def mostrar_historico(qid, dados):
    st.markdown("**Histórico de tentativas**")
    total_paginas = math.ceil(dados.respondidas / TENTATIVAS_POR_PAGINA)
    pagina = st.number_input("Página das tentativas", min_value=1, max_value=total_paginas, value=1,
                             key=f"hist_pag_{qid}") if total_paginas > 1 else 1
    linhas = estatisticas.historico_questao(qid, TENTATIVAS_POR_PAGINA,
                                           (pagina - 1) * TENTATIVAS_POR_PAGINA)
    resultados = {1: "Acerto", 0: "Erro", None: "Discursiva"}
    st.dataframe([
        {"Data": data_br(r["respondida_em"], True), "Sessão": r["sessao_id"], "Modo": MODOS[r["modo"]],
         "Resultado": "Pendente" if r["pendente"] else resultados[r["correta"]],
         "Sua resposta": r["resposta"], "Gabarito da época": r["gabarito"] or "—",
         "Tempo (s)": r["tempo_segundos"], "Confiança": CONFIANCAS.get(r["confianca"], "—")}
        for r in linhas
    ], hide_index=True, use_container_width=True)
    st.caption("Em sessões embaralhadas, as letras são as que apareceram na tela. "
               "Correções pendentes aparecem após finalizar a sessão sem consulta.")

st.title("🗂️ Banco de questões")
if "_msg_bq" in st.session_state:
    st.success(st.session_state.pop("_msg_bq"))

rotulos = sv.assuntos.rotulos_assuntos()
novo_filtro = st.session_state.pop("_filtro_banco_estatisticas", None)
if novo_filtro is not None:
    for chave in list(st.session_state):
        if chave.startswith("bq_"):
            del st.session_state[chave]
    st.session_state["_filtro_banco_base"] = novo_filtro
    if novo_filtro.questao_id is not None:
        st.session_state["_historico_questao_aberto"] = novo_filtro.questao_id
filtro = filtros_questoes(sv.questoes, sv.assuntos, "bq",
                          estado_inicial=st.session_state.get("_filtro_banco_base"))
total = sv.questoes.contar_questoes(filtro)
paginas = max(1, math.ceil(total / POR_PAGINA))

topo1, topo2 = st.columns([3, 1])
topo1.markdown(f"**{total}** questão(ões) encontrada(s)")
pagina = topo2.number_input("Página", min_value=1, max_value=paginas, value=1, step=1) if paginas > 1 else 1

if total == 0:
    st.info("Nenhuma questão com esses filtros. Use **Cadastrar questão** no menu para começar.")

lista = sv.questoes.listar_questoes(filtro, POR_PAGINA, (int(pagina) - 1) * POR_PAGINA)
resumos = estatisticas.resumos_questoes([r["id"] for r in lista])
for r in lista:
    partes = [f"#{r['id']}", r["banca"] or "—", str(r["ano"] or ""), r["disciplinas"] or "",
              DIFICULDADES[r["dificuldade"]]]
    titulo = " · ".join(p for p in partes if p) + "  —  " + resumo(r["enunciado"])
    ver_historico = st.session_state.get("_historico_questao_aberto") == r["id"]
    with st.expander(titulo, expanded=ver_historico or filtro.questao_id == r["id"]):
        q = sv.questoes.obter_questao(r["id"])
        mostrar_questao(q, rotulos, sv)
        dados = resumos.get(q.id)
        if dados:
            a, b, c, d = st.columns(4)
            a.metric("Tentativas", dados.respondidas)
            b.metric("Acertos", dados.acertos)
            c.metric("Erros", dados.erros)
            d.metric("Taxa nas corrigidas", f"{dados.taxa:.0%}" if dados.taxa is not None else "—")
            if dados.respondidas > dados.corrigidas:
                st.caption(f"{dados.pendentes} pendente(s) · "
                           f"{dados.respondidas - dados.corrigidas - dados.pendentes} discursiva(s).")
            if st.button("Ocultar tentativas" if ver_historico else "Ver tentativas", key=f"hist_{q.id}"):
                st.session_state["_historico_questao_aberto"] = None if ver_historico else q.id
                st.rerun()
            if ver_historico:
                mostrar_historico(q.id, dados)
        elif not q.mesclada_em_id:
            st.caption("Ainda sem tentativas.")
        b1, b2, b3, _ = st.columns([1, 1, 1, 3])
        if b1.button("✏️ Editar", key=f"ed_{q.id}"):
            st.session_state["editar_questao_id"] = q.id
            st.switch_page("pages/add_question.py")
        if q.mesclada_em_id:
            b2.caption("Mesclada: não pode ser restaurada.")
        else:
            rotulo = "♻️ Restaurar" if q.arquivada else "🗄️ Arquivar"
            if b2.button(rotulo, key=f"arq_{q.id}",
                         help="Arquivar esconde a questão das listas, sem apagar nada."):
                try:
                    sv.questoes.definir_arquivada(q.id, not q.arquivada)
                except ErroNegocio as erro:
                    st.error(str(erro))
                else:
                    st.session_state["_msg_bq"] = (
                        f"Questão #{q.id} " + ("restaurada." if q.arquivada else "arquivada."))
                    st.rerun()
            if b3.button("🔍 Similares", key=f"sim_{q.id}"):
                aberto = st.session_state.get("_sim_aberto")
                st.session_state["_sim_aberto"] = None if aberto == q.id else q.id
                st.rerun()

        if st.session_state.get("_sim_aberto") == q.id:
            parecidas = sv.questoes.buscar_similares(q, ignorar_id=q.id)
            if not parecidas:
                st.info("Nenhuma questão muito parecida (limite: 70% de semelhança).")
            for x in parecidas:
                outra = sv.questoes.obter_questao(x.id)
                st.markdown(f"##### #{x.id} — {x.similaridade:.0%} parecida"
                            + (" (arquivada)" if x.arquivada else ""))
                e, d = st.columns(2)
                with e:
                    mostrar_comparacao(f"#{q.id}", q.enunciado, q.alternativas)
                with d:
                    mostrar_comparacao(f"#{x.id}", outra.enunciado, outra.alternativas)
                for manter, descartar in ((q.id, x.id), (x.id, q.id)):
                    with st.popover(f"Manter #{manter} e mesclar #{descartar}"):
                        st.caption(f"A #{descartar} será arquivada (não apagada) e apontará "
                                   f"para a #{manter}. Assuntos, tags, anexos e comentários "
                                   "das duas serão unidos. Não dá para desfazer pela interface.")
                        if st.button("Confirmar mesclagem", key=f"mg_{manter}_{descartar}"):
                            try:
                                avisos = sv.questoes.mesclar_questoes(manter, descartar)
                            except ErroNegocio as erro:
                                st.error(str(erro))
                            else:
                                st.session_state["_sim_aberto"] = None
                                st.session_state["_msg_bq"] = (
                                    f"#{descartar} mesclada na #{manter}. " + " ".join(avisos))
                                st.rerun()
