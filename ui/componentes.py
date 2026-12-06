"""Blocos de interface reutilizados por várias páginas."""
from __future__ import annotations

import streamlit as st

from models.question import DIFICULDADES, TIPOS, Questao, letras
from ui.formatacao import data_br


def mostrar_comparacao(titulo: str, enunciado: str, alternativas: list[str], limite: int = 400) -> None:
    """Versão compacta de uma questão, para comparar lado a lado."""
    st.markdown(f"**{titulo}**")
    texto = " ".join(enunciado.split())
    st.write(texto if len(texto) <= limite else texto[: limite - 1] + "…")
    for letra, alt in zip(letras(len(alternativas)), alternativas):
        alt = " ".join(alt.split())
        st.caption(f"{letra}) " + (alt if len(alt) <= 160 else alt[:159] + "…"))


def mostrar_questao(q: Questao, rotulos: dict[int, str], sv, mostrar_gabarito: bool = True,
                   mostrar_metadados: bool = True) -> None:
    if q.mesclada_em_id:
        st.warning(f"Esta questão foi mesclada na #{q.mesclada_em_id} e está arquivada "
                   "(nada foi apagado).")
    st.markdown(q.enunciado)
    for anexo in q.anexos:
        caminho = sv.questoes.caminho_anexo(anexo)
        if not caminho.exists():
            st.warning(f"Anexo não encontrado no disco: {anexo.nome_original}")
        elif caminho.suffix.lower() == ".pdf":
            st.download_button(f"📎 {anexo.nome_original}", caminho.read_bytes(),
                               file_name=anexo.nome_original, key=f"anx_{q.id}_{anexo.id}")
        else:
            st.image(str(caminho), caption=anexo.nome_original)
    if q.alternativas:
        for letra, texto in zip(letras(len(q.alternativas)), q.alternativas):
            st.markdown(f"**{letra})** {texto}")
    if mostrar_gabarito:
        if q.tipo == "discursiva":
            if q.gabarito:
                st.markdown(f"**Resposta-modelo:** {q.gabarito}")
        elif q.gabarito:
            st.success(f"Gabarito: **{q.gabarito}**")
        else:
            st.caption("Sem gabarito oficial.")
        if q.comentario:
            st.info(f"**Comentário:** {q.comentario}")
        observacoes = sv.resolucao.observacoes_da_questao(q.id)
        if observacoes:
            st.markdown("**Observações das tentativas**")
            for nota in observacoes:
                st.caption(f'{data_br(nota["respondida_em"], True)} · Sessão #{nota["sessao_id"]}')
                st.text(nota["observacao"])
    if not mostrar_metadados:
        return
    meta = [TIPOS[q.tipo], DIFICULDADES[q.dificuldade]]
    if q.banca:
        meta.append(q.banca)
    if q.concurso:
        meta.append(q.concurso)
    if q.ano:
        meta.append(str(q.ano))
    if q.cargo:
        meta.append(q.cargo)
    st.caption(" · ".join(meta))
    st.caption("Assuntos: " + "; ".join(rotulos.get(a, "?") for a in q.assunto_ids))
    if q.tags:
        st.caption("Tags: " + ", ".join(q.tags))
    if q.referencia:
        st.caption(f"Referência: {q.referencia}")
    if q.url_origem:
        st.caption(f"Fonte: {q.url_origem}")
    if q.observacoes:
        st.caption(f"Observações: {q.observacoes}")
    st.caption(f"Cadastrada em {data_br(q.criado_em)} · atualizada em {data_br(q.atualizado_em)}")
