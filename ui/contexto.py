"""Ponto único onde a interface obtém os serviços.

Trocar o Streamlit por outra interface significa apenas escrever outro
"contexto" como este: os serviços e o banco não mudam.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import streamlit as st

import config
from database.connection import Database
from database.migrations import migrar, versao_atual
from services.question_service import QuestionService
from services.solve_service import SolveService
from services.subject_service import SubjectService


@dataclass
class Servicos:
    db: Database
    dados_dir: Path
    caminho_banco: Path
    versao_esquema: int
    questoes: QuestionService
    assuntos: SubjectService
    resolucao: SolveService


@st.cache_resource(show_spinner="Abrindo o banco de dados…")
def servicos() -> Servicos:
    base = config.garantir_diretorios()
    caminho = config.caminho_banco(base)
    migrar(caminho, config.diretorio_backups(base))
    db = Database(caminho)
    questoes = QuestionService(db, base)
    return Servicos(
        db=db, dados_dir=base, caminho_banco=caminho, versao_esquema=versao_atual(caminho),
        questoes=questoes, assuntos=SubjectService(db), resolucao=SolveService(db, questoes),
    )
