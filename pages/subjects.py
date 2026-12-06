"""Disciplinas, assuntos e subassuntos."""
import streamlit as st

from services.erros import ErroNegocio
from ui.contexto import servicos

sv = servicos()
svc = sv.assuntos
ss = st.session_state

st.title("📚 Disciplinas e assuntos")
if "_msg_subj" in ss:
    st.success(ss.pop("_msg_subj"))


def executar(acao, mensagem: str) -> None:
    try:
        acao()
    except ErroNegocio as erro:
        st.error(str(erro))
        return
    ss["_msg_subj"] = mensagem
    st.rerun()


arvore = svc.arvore()
por_id = {d.id: d for d in arvore}
aba_estrutura, aba_disc, aba_ass = st.tabs(["Estrutura", "Disciplinas", "Assuntos"])

# ------------------------------------------------------------- estrutura
with aba_estrutura:
    st.caption("Esta estrutura é só um ponto de partida: ajuste tudo conforme o edital oficial.")
    for d in arvore:
        with st.expander(f"{d.nome} — {d.total_questoes} questão(ões) · peso {d.peso}"):
            if not d.assuntos:
                st.write("Sem assuntos.")
            for a in d.assuntos:
                st.markdown(f"- **{a.nome}** — {a.total_questoes} questão(ões) · peso {a.peso}")
                for f in a.filhos:
                    st.markdown(f"    - {f.nome} — {f.total_questoes} questão(ões)")

# ----------------------------------------------------------- disciplinas
with aba_disc:
    with st.form("form_nova_disciplina", clear_on_submit=True):
        st.subheader("Nova disciplina")
        n1, n2 = st.columns([3, 1])
        nome = n1.text_input("Nome")
        peso = n2.number_input("Peso (1-5)", 1, 5, 3, help="Importância no edital")
        if st.form_submit_button("Criar disciplina"):
            executar(lambda: svc.criar_disciplina(nome, peso), f"Disciplina “{nome}” criada.")

    st.subheader("Editar disciplina")
    d_id = st.selectbox("Disciplina", list(por_id), format_func=lambda i: por_id[i].nome,
                        key="sel_disc_edit")
    d = por_id[d_id] if d_id is not None else None
    if d:
        e1, e2 = st.columns([3, 1])
        novo_nome = e1.text_input("Nome", d.nome, key=f"dn_{d.id}")
        novo_peso = e2.number_input("Peso (1-5)", 1, 5, d.peso, key=f"dp_{d.id}")
        b1, b2 = st.columns([1, 3])
        if b1.button("Salvar disciplina", key=f"ds_{d.id}"):
            executar(lambda: svc.editar_disciplina(d.id, novo_nome, novo_peso),
                     "Disciplina atualizada.")
        with b2.popover("🗑️ Excluir disciplina"):
            st.caption("Só é possível se a disciplina não tiver mais assuntos.")
            if st.button("Confirmar exclusão", key=f"dx_{d.id}"):
                executar(lambda: svc.excluir_disciplina(d.id), f"Disciplina “{d.nome}” excluída.")

# --------------------------------------------------------------- assuntos
with aba_ass:
    if not arvore:
        st.info("Crie uma disciplina primeiro.")
        st.stop()
    disc_id = st.selectbox("Disciplina", list(por_id), format_func=lambda i: por_id[i].nome,
                           key="sel_disc_ass")
    disc = por_id[disc_id]
    topo = {a.id: a for a in disc.assuntos}

    with st.form(f"form_novo_assunto_{disc.id}", clear_on_submit=True):
        st.subheader("Novo assunto ou subassunto")
        f1, f2, f3 = st.columns([3, 2, 1])
        nome_a = f1.text_input("Nome")
        pai = f2.selectbox("Dentro de", [None] + list(topo),
                           format_func=lambda i: "(nível principal)" if i is None else topo[i].nome)
        peso_a = f3.number_input("Peso (1-5)", 1, 5, 3)
        if st.form_submit_button("Criar"):
            executar(lambda: svc.criar_assunto(disc.id, nome_a, pai, peso_a),
                     f"“{nome_a}” criado.")

    st.subheader("Editar, mover, mesclar ou excluir")
    itens = {}
    for a in disc.assuntos:
        itens[a.id] = (a.nome, a)
        for f in a.filhos:
            itens[f.id] = (f"{a.nome} › {f.nome}", f)
    if not itens:
        st.write("Esta disciplina ainda não tem assuntos.")
        st.stop()
    escolhido_id = st.selectbox("Assunto", list(itens), format_func=lambda i: itens[i][0],
                                key=f"sel_ass_{disc.id}")
    alvo = itens[escolhido_id][1]
    tem_filhos = bool(alvo.filhos)

    g1, g2 = st.columns([3, 1])
    nome_e = g1.text_input("Nome", alvo.nome, key=f"an_{alvo.id}")
    peso_e = g2.number_input("Peso (1-5)", 1, 5, alvo.peso, key=f"ap_{alvo.id}")
    if st.button("Salvar alterações", key=f"as_{alvo.id}"):
        executar(lambda: svc.editar_assunto(alvo.id, nome_e, peso_e), "Assunto atualizado.")

    with st.expander("↔️ Mover para outra disciplina ou assunto"):
        dest_id = st.selectbox("Disciplina de destino", list(por_id),
                               format_func=lambda i: por_id[i].nome, key=f"mv_d_{alvo.id}")
        dest_disc = por_id[dest_id]
        opcoes_pai = [None] if tem_filhos else [None] + [
            a.id for a in dest_disc.assuntos if a.id != alvo.id]
        nomes_pai = {a.id: a.nome for a in dest_disc.assuntos}
        dest_pai = st.selectbox("Dentro de", opcoes_pai, key=f"mv_p_{alvo.id}_{dest_disc.id}",
                                format_func=lambda i: "(nível principal)" if i is None else nomes_pai[i])
        st.caption("As questões continuam ligadas ao assunto; nada se perde ao mover.")
        if st.button("Mover", key=f"mv_{alvo.id}"):
            executar(lambda: svc.mover_assunto(alvo.id, dest_disc.id, dest_pai), "Assunto movido.")

    with st.expander("🔀 Mesclar em outro assunto"):
        rotulos = {i: r for i, r in svc.rotulos_assuntos().items() if i != alvo.id}
        destino = st.selectbox("Mesclar dentro de", list(rotulos), format_func=rotulos.get,
                               key=f"mg_{alvo.id}")
        st.caption("Todas as questões deste assunto passam para o destino e este assunto é removido.")
        if tem_filhos:
            st.warning("Este assunto tem subassuntos: mova-os antes de mesclar.")
        elif st.button("Mesclar", key=f"mgb_{alvo.id}"):
            executar(lambda: svc.mesclar_assunto(alvo.id, destino), "Assuntos mesclados.")

    with st.expander("🗑️ Excluir"):
        st.caption("Só é possível se não houver subassuntos nem questões (use Mesclar nesse caso).")
        if st.button("Confirmar exclusão", key=f"ax_{alvo.id}"):
            executar(lambda: svc.excluir_assunto(alvo.id), "Assunto excluído.")
