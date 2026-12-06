"""Cadastro e edição de questões."""
from __future__ import annotations

import streamlit as st

from models.question import DIFICULDADES, TIPOS, Questao, letras
from services.erros import ErroNegocio, ErroValidacao
from ui.componentes import mostrar_comparacao
from ui.contexto import servicos

sv = servicos()
ss = st.session_state
NENHUMA, OUTRA = "(nenhuma)", "➕ Nova banca…"
# Campos que podem ser mantidos entre um cadastro e o próximo (mesma prova).
CHAVES_PROVA = {"f_banca_sel", "f_banca_nova", "f_concurso", "f_ano", "f_cargo",
                "f_assuntos", "f_dificuldade", "f_tipo", "f_n_alt"}

rotulos = sv.assuntos.rotulos_assuntos()
bancas = [b["nome"] for b in sv.questoes.listar_bancas()]


def limpar(manter_prova: bool) -> None:
    for chave in list(ss.keys()):
        if chave.startswith("f_") and not (manter_prova and chave in CHAVES_PROVA):
            del ss[chave]


def carregar(q: Questao) -> None:
    """Preenche o formulário com uma questão existente (modo edição)."""
    ss["f_tipo"] = q.tipo
    ss["f_enunciado"] = q.enunciado
    ss["f_n_alt"] = max(2, len(q.alternativas)) if q.alternativas else 5
    for i, texto in enumerate(q.alternativas):
        ss[f"f_alt_{i}"] = texto
    if q.tipo == "multipla_escolha":
        ss["f_gab_mc"] = q.gabarito
    elif q.tipo == "verdadeiro_falso":
        ss["f_gab_vf"] = q.gabarito
    else:
        ss["f_gab_txt"] = q.gabarito or ""
    ss["f_comentario"] = q.comentario or ""
    ss["f_assuntos"] = [a for a in q.assunto_ids if a in rotulos]
    ss["f_dificuldade"] = q.dificuldade
    if not q.banca:
        ss["f_banca_sel"] = NENHUMA
    elif q.banca in bancas:
        ss["f_banca_sel"] = q.banca
    else:
        ss["f_banca_sel"], ss["f_banca_nova"] = OUTRA, q.banca
    ss["f_concurso"] = q.concurso or ""
    ss["f_ano"] = q.ano
    ss["f_cargo"] = q.cargo or ""
    ss["f_url"] = q.url_origem or ""
    ss["f_ref"] = q.referencia or ""
    ss["f_obs"] = q.observacoes or ""
    ss["f_tags"] = ", ".join(q.tags)


def montar(questao_id: int | None) -> Questao:
    tipo = ss["f_tipo"]
    n = int(ss.get("f_n_alt", 5))
    if tipo == "multipla_escolha":
        alternativas, gabarito = [ss.get(f"f_alt_{i}", "") for i in range(n)], ss.get("f_gab_mc")
    elif tipo == "verdadeiro_falso":
        alternativas, gabarito = [], ss.get("f_gab_vf")
    else:
        alternativas, gabarito = [], ss.get("f_gab_txt")
    sel = ss.get("f_banca_sel")
    banca = ss.get("f_banca_nova") if sel == OUTRA else (None if sel == NENHUMA else sel)
    ano = ss.get("f_ano")
    return Questao(
        id=questao_id, tipo=tipo, enunciado=ss.get("f_enunciado", ""), gabarito=gabarito,
        alternativas=alternativas, assunto_ids=list(ss.get("f_assuntos", [])),
        comentario=ss.get("f_comentario"), referencia=ss.get("f_ref"),
        url_origem=ss.get("f_url"), dificuldade=ss.get("f_dificuldade", "medio"),
        banca=banca, concurso=ss.get("f_concurso"), ano=int(ano) if ano else None,
        cargo=ss.get("f_cargo"), observacoes=ss.get("f_obs"),
        tags=(ss.get("f_tags") or "").split(","),
    )


# ---------------------------------------------------------------- estado/modo
editando = ss.get("editar_questao_id")
flag_limpar = ss.pop("_limpar_form", None)
if flag_limpar is not None:
    limpar(flag_limpar)
if editando and ss.get("_form_carregado") != editando:
    try:
        original = sv.questoes.obter_questao(editando)
    except ErroNegocio as erro:
        st.error(str(erro))
        ss.pop("editar_questao_id", None)
        st.stop()
    limpar(False)
    carregar(original)
    ss["_form_carregado"] = editando
if not editando:
    ss.pop("_form_carregado", None)

ss.setdefault("f_tipo", "multipla_escolha")
ss.setdefault("f_n_alt", 5)
ss.setdefault("f_dificuldade", "medio")
ss.setdefault("f_banca_sel", "FCC" if "FCC" in bancas else NENHUMA)
if ss["f_banca_sel"] not in bancas + [NENHUMA, OUTRA]:
    ss["f_banca_sel"] = NENHUMA

# ------------------------------------------------------------------- tela
st.title(f"✏️ Editar questão #{editando}" if editando else "➕ Cadastrar questão")
if "_msg" in ss:
    st.success(ss.pop("_msg"))
if editando and st.button("↩️ Cancelar edição"):
    ss.pop("editar_questao_id", None)
    ss.pop("_form_carregado", None)
    ss["_limpar_form"] = False
    if ss.pop("_voltar_resolucao", False):
        st.switch_page("pages/solve_questions.py")
    st.rerun()

if not rotulos:
    st.warning("Não há assuntos cadastrados. Crie ao menos um em **Disciplinas e assuntos**.")

st.radio("Tipo de questão", list(TIPOS), format_func=TIPOS.get, horizontal=True, key="f_tipo")
st.text_area("Enunciado *", height=170, key="f_enunciado")

tipo = ss["f_tipo"]
if tipo == "multipla_escolha":
    st.number_input("Número de alternativas", min_value=2, max_value=8, step=1, key="f_n_alt")
    n = int(ss["f_n_alt"])
    for i, letra in enumerate(letras(n)):
        st.text_area(f"Alternativa {letra}", height=68, key=f"f_alt_{i}")
    if ss.get("f_gab_mc") not in letras(n):
        ss.pop("f_gab_mc", None)
    st.selectbox("Gabarito *", letras(n), index=None, placeholder="Escolha a letra correta",
                 key="f_gab_mc")
elif tipo == "verdadeiro_falso":
    st.radio("Gabarito *", ["V", "F"], index=None, horizontal=True, key="f_gab_vf")
else:
    st.text_area("Resposta-modelo (opcional)", height=120, key="f_gab_txt")

st.text_area("Comentário explicativo", height=120, key="f_comentario")

c1, c2 = st.columns([3, 2])
c1.multiselect("Assuntos * (pode escolher mais de um)", list(rotulos),
               format_func=lambda a: rotulos[a], key="f_assuntos",
               placeholder="Digite para buscar: disciplina › assunto")
c2.radio("Dificuldade", list(DIFICULDADES), format_func=DIFICULDADES.get, horizontal=True,
         key="f_dificuldade")

with st.expander("Prova de origem e fontes", expanded=True):
    b1, b2, b3, b4 = st.columns([1, 1, 2, 1])
    b1.selectbox("Banca", [NENHUMA] + bancas + [OUTRA], key="f_banca_sel")
    if ss["f_banca_sel"] == OUTRA:
        b2.text_input("Nome da nova banca", key="f_banca_nova")
    b3.text_input("Concurso / instituição", key="f_concurso")
    b4.number_input("Ano da prova", min_value=1950, max_value=2100, value=None, step=1,
                    key="f_ano")
    d1, d2 = st.columns(2)
    d1.text_input("Cargo", key="f_cargo")
    d2.text_input("URL de origem", key="f_url")
    st.text_input("Referência bibliográfica ou legislativa", key="f_ref")

with st.expander("Tags, observações e anexos"):
    st.text_input("Tags (separadas por vírgula)", key="f_tags",
                  help="Existentes: " + (", ".join(sv.questoes.listar_tags()) or "nenhuma ainda"))
    st.text_area("Observações pessoais", height=90, key="f_obs")
    if editando:
        for anexo in sv.questoes.obter_questao(editando).anexos:
            col_a, col_b = st.columns([4, 1])
            col_a.write(f"📎 {anexo.nome_original}")
            if col_b.button("Remover", key=f"rm_anx_{anexo.id}"):
                sv.questoes.remover_anexo(anexo.id)
                st.rerun()
    st.file_uploader("Adicionar imagem ou PDF", accept_multiple_files=True,
                     type=["png", "jpg", "jpeg", "gif", "webp", "pdf"], key="f_anexos")

if not editando:
    st.checkbox("Manter banca, concurso, ano, cargo e assuntos para a próxima questão",
                value=True, key="opt_manter")


def tentar_salvar(confirmado: bool, mesclar_em: int | None = None) -> None:
    """Valida; se houver questões muito parecidas, avisa antes (a menos que confirmado)."""
    ss.pop("_similares", None)
    questao = montar(editando)
    try:
        sv.questoes.validar(questao)
    except ErroValidacao as erro:
        st.error("Corrija antes de salvar:\n\n" + "\n".join(f"- {e}" for e in erro.erros))
        return
    if not confirmado:
        parecidas = sv.questoes.buscar_similares(questao, ignorar_id=editando)
        if parecidas:
            ss["_similares"] = [(x.id, x.similaridade, x.arquivada) for x in parecidas]
            return
    try:
        if editando:
            sv.questoes.atualizar_questao(questao)
            qid = editando
        else:
            qid = sv.questoes.criar_questao(questao)
        avisos = []
        for arquivo in ss.get("f_anexos") or []:
            try:
                sv.questoes.adicionar_anexo(qid, arquivo.name, arquivo.getvalue())
            except ErroNegocio as erro:
                avisos.append(f"Anexo “{arquivo.name}” não salvo: {erro}")
        if mesclar_em:
            avisos += sv.questoes.mesclar_questoes(mesclar_em, qid)
    except ErroNegocio as erro:
        st.error(str(erro))
        return
    if editando:
        ss.pop("editar_questao_id", None)
        ss.pop("_form_carregado", None)
        ss["_limpar_form"] = False
        ss["_msg"] = f"Questão #{qid} atualizada."
    else:
        ss["_limpar_form"] = bool(ss.get("opt_manter", True))
        if mesclar_em:
            ss["_msg"] = f"Salva e mesclada na questão #{mesclar_em} (a #{qid} ficou arquivada)."
        else:
            ss["_msg"] = f"Questão #{qid} cadastrada. Pode cadastrar a próxima."
    if avisos:
        ss["_msg"] += "  ⚠️ " + " ".join(avisos)
    if editando and ss.pop("_voltar_resolucao", False):
        ss["_msg_resolucao"] = ss.pop("_msg")
        st.switch_page("pages/solve_questions.py")
    st.rerun()


if st.button("💾 Salvar alterações" if editando else "💾 Salvar questão", type="primary"):
    tentar_salvar(False)

if ss.get("_similares"):
    st.warning("**Encontrei questão(ões) muito parecida(s).** Compare antes de salvar "
               "(a semelhança considera enunciado e alternativas):")
    atual = montar(editando)
    for sid, score, arquivada in ss["_similares"]:
        try:
            outra = sv.questoes.obter_questao(sid)
        except ErroNegocio:
            continue
        st.markdown(f"##### #{sid} — {score:.0%} parecida" + (" (arquivada)" if arquivada else ""))
        e, d = st.columns(2)
        with e:
            mostrar_comparacao("Esta (nova)" if not editando else "Esta (editando)",
                               atual.enunciado, [a for a in atual.alternativas if a.strip()])
        with d:
            mostrar_comparacao(f"Já cadastrada #{sid}", outra.enunciado, outra.alternativas)
        if not editando and not arquivada:
            if st.button(f"🔀 Salvar e mesclar na #{sid}", key=f"mescla_{sid}",
                         help=f"Mantém a #{sid}, aproveita o que a nova tiver a mais "
                              "(comentário, assuntos, tags, anexos) e arquiva a nova."):
                tentar_salvar(True, mesclar_em=sid)
    if st.button("Salvar mesmo assim (como questão separada)"):
        tentar_salvar(True)
