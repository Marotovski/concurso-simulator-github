"""Concurso Simulator — ponto de entrada.

Executar:  streamlit run app.py
"""
import sqlite3

import streamlit as st

st.set_page_config(page_title="Concurso Simulator", page_icon="📚", layout="wide")

from database.migrations import ErroMigracao  # noqa: E402
from services.instalacao import preparar_instalacao  # noqa: E402
from services.erros import ErroNegocio  # noqa: E402
from ui.contexto import servicos  # noqa: E402
import config  # noqa: E402

def boas_vindas():
    st.title("Começar no Concurso Simulator")
    st.write("Escolha como começar. Seus dados ficam no seu computador.")
    st.markdown("**Com prova de exemplo:** 40 questões de Analista Fiscal Tributário da "
                "Prefeitura de Caraúbas (PB), Edital 01/2024. Inclui gabarito final e duas "
                "questões anuladas, que ficam arquivadas.")
    exemplo, vazio = st.columns(2)
    com_exemplo = exemplo.button("Começar com a prova de exemplo", type="primary")
    sem_exemplo = vazio.button("Começar com banco vazio")
    if com_exemplo or sem_exemplo:
        try:
            preparar_instalacao(config.diretorio_dados(), com_exemplo=com_exemplo)
        except (ErroMigracao, ErroNegocio, OSError, ValueError, sqlite3.Error) as erro:
            st.error(f"Não foi possível preparar a instalação: {erro}")
        else:
            st.rerun()


if not config.caminho_banco().exists():
    st.navigation([st.Page(boas_vindas, title="Começar")], position="hidden").run()
    st.stop()

try:
    servicos()
except ErroMigracao as erro:
    st.error(f"Não foi possível preparar o banco de dados:\n\n{erro}")
    st.stop()

# Navegação explícita (o Streamlit não usa a descoberta automática da pasta pages/).
# Seções das próximas etapas entram aqui à medida que forem implementadas.
navegacao = st.navigation({"Concurso Simulator": [
    st.Page("pages/questions.py", title="Banco de questões", icon="🗂️", default=True),
    st.Page("pages/add_question.py", title="Cadastrar questão", icon="➕"),
    st.Page("pages/solve_questions.py", title="Resolver questões"),
    st.Page("pages/statistics.py", title="Estatísticas", icon="📊"),
    st.Page("pages/subjects.py", title="Disciplinas e assuntos", icon="📚"),
    st.Page("pages/settings.py", title="Configurações e backup", icon="⚙️"),
]})
navegacao.run()
