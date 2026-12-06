"""Configurações e informações sobre onde os dados estão."""
import streamlit as st

import config
from ui.contexto import servicos
from ui.formatacao import data_br

sv = servicos()
st.title("⚙️ Configurações e backup")

st.subheader("Onde seus dados estão guardados")
st.code(str(sv.dados_dir), language=None)
anexos_dir = config.diretorio_anexos(sv.dados_dir)
backups_dir = config.diretorio_backups(sv.dados_dir)
tamanho = sv.caminho_banco.stat().st_size / 1024
st.markdown(
    f"- **Banco de dados:** `{sv.caminho_banco}` ({tamanho:,.0f} KB)\n"
    f"- **Anexos (imagens/PDFs):** `{anexos_dir}`\n"
    f"- **Cópias de segurança:** `{backups_dir}`\n"
    f"- **Versão do esquema do banco:** {sv.versao_esquema}"
)
st.caption("Para usar outra pasta, defina a variável de ambiente BANCO_QUESTOES_DIR "
           "antes de iniciar o programa (veja o README).")

st.subheader("Resumo")
c1, c2 = st.columns(2)
c1.metric("Questões ativas", sv.questoes.contar_questoes())
from models.question import FiltroQuestoes  # noqa: E402
c2.metric("Questões arquivadas", sv.questoes.contar_questoes(FiltroQuestoes(arquivadas=True)))

st.subheader("Backup")
st.info(
    "Exportação, backup completo e restauração pela interface chegam na **Etapa 6**.\n\n"
    "Enquanto isso, para copiar seus dados com segurança: feche o programa e copie a "
    "pasta inteira indicada acima para um pen drive ou nuvem pessoal. "
    "Essa pasta contém tudo (banco e anexos)."
)

copias = sorted(backups_dir.glob("*.db"), reverse=True)
if copias:
    st.subheader("Cópias automáticas feitas antes de atualizações do banco")
    for arq in copias[:10]:
        st.write(f"`{arq.name}` — {arq.stat().st_size / 1024:,.0f} KB")
