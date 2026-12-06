"""Controles de filtro usados no banco e nas estatísticas."""
from __future__ import annotations

import streamlit as st

from models.question import DIFICULDADES, TIPOS, FiltroQuestoes


def filtros_questoes(questoes, assuntos, prefixo, historico=False, estado_inicial=None):
    arvore = assuntos.arvore()
    bancas = {b["nome"]: b["id"] for b in questoes.listar_bancas()}
    inicial = estado_inicial or FiltroQuestoes()
    disciplina_inicial = next((d.nome for d in arvore if d.id == inicial.disciplina_id), "Todas")
    with st.expander("🔎 Filtros do banco", expanded=not historico):
        c1, c2, c3 = st.columns([2, 1, 1])
        texto = c1.text_input("Buscar no texto", value=inicial.texto, key=f"{prefixo}_texto")
        disciplinas = ["Todas"] + [d.nome for d in arvore]
        disc_nome = c2.selectbox("Disciplina", disciplinas, index=disciplinas.index(disciplina_inicial),
                                key=f"{prefixo}_disc")
        nomes_bancas = ["Todas"] + list(bancas)
        banca_inicial = next((n for n, i in bancas.items() if i == inicial.banca_id), "Todas")
        banca = c3.selectbox("Banca", nomes_bancas, index=nomes_bancas.index(banca_inicial),
                             key=f"{prefixo}_banca")

        disciplina = next((d for d in arvore if d.nome == disc_nome), None)
        opcoes = {}
        if disciplina:
            for a in disciplina.assuntos:
                opcoes[a.id] = a.nome
                opcoes.update({f.id: f"{a.nome} › {f.nome}" for f in a.filhos})
        c4, c5, c6, c7, c8 = st.columns([2, 1, 1, 1, 1])
        selecionados = c4.multiselect(
            "Assuntos (inclui subassuntos)", list(opcoes), format_func=opcoes.get,
            default=[a for a in inicial.assunto_ids if a in opcoes],
            key=f"{prefixo}_ass_{disciplina.id if disciplina else 0}",
            disabled=disciplina is None,
            placeholder="Escolha uma disciplina primeiro" if disciplina is None else "Todos",
        )
        dificuldades = [None] + list(DIFICULDADES)
        tipos = [None] + list(TIPOS)
        anos = [None] + questoes.listar_anos()
        tags = [None] + questoes.listar_tags()
        dificuldade = c5.selectbox("Dificuldade", dificuldades,
                                   index=dificuldades.index(inicial.dificuldade),
                                   format_func=lambda k: DIFICULDADES.get(k, "Todas"),
                                   key=f"{prefixo}_dif")
        tipo = c6.selectbox("Tipo", tipos, index=tipos.index(inicial.tipo),
                            format_func=lambda k: TIPOS.get(k, "Todos"), key=f"{prefixo}_tipo")
        ano = c7.selectbox("Ano", anos, index=anos.index(inicial.ano) if inicial.ano in anos else 0,
                           format_func=lambda k: "Todos" if k is None else str(k), key=f"{prefixo}_ano")
        tag = c8.selectbox("Tag", tags, index=tags.index(inicial.tag) if inicial.tag in tags else 0,
                           format_func=lambda k: "Todas" if k is None else k, key=f"{prefixo}_tag")
        extra1, extra2 = st.columns(2)
        estados = {None: "Todas", False: "Somente ativas", True: "Somente arquivadas"}
        arquivadas = extra1.selectbox("Questões", list(estados), format_func=estados.get,
                                      index=0 if historico else list(estados).index(inicial.arquivadas),
                                      key=f"{prefixo}_estado")
        qid = extra2.number_input("Número no banco", value=inicial.questao_id,
                                  min_value=1, step=1, placeholder="Qualquer número",
                                  key=f"{prefixo}_id")
    return FiltroQuestoes(texto=texto, questao_id=qid, disciplina_id=disciplina.id if disciplina else None,
                         assunto_ids=selecionados, banca_id=bancas.get(banca), dificuldade=dificuldade,
                         tipo=tipo, tag=tag, ano=ano, arquivadas=arquivadas)
