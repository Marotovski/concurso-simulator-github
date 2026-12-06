"""Prepara uma instalação nova com ou sem o caderno de exemplo."""
from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

import config
from database.connection import Database
from database.migrations import migrar
from models.question import Questao
from services.question_service import QuestionService

BASE_EXEMPLO = Path(__file__).resolve().parents[1] / "dados_exemplo" / "caraubas_01_2024.json"
_instalacao = Lock()


def preparar_instalacao(base: Path, com_exemplo: bool) -> bool:
    """Instala um banco novo sem modificar um banco já existente."""
    caminho = config.caminho_banco(base)
    with _instalacao:
        if caminho.exists():
            return False
        config.garantir_diretorios(base)
        # Só disponibiliza o banco depois que as migrações e a carga terminarem.
        with TemporaryDirectory(dir=base, prefix="instalacao_") as temporario:
            preparado = config.caminho_banco(Path(temporario))
            migrar(preparado)
            if com_exemplo:
                _carregar_exemplo(QuestionService(Database(preparado), base))
            try:
                os.link(preparado, caminho)
            except FileExistsError:
                return False
    return True


def _carregar_exemplo(servico: QuestionService) -> None:
    dados = json.loads(BASE_EXEMPLO.read_text(encoding="utf-8"))
    with servico.db.conectar() as c:
        disciplinas = {r["nome"]: r["id"] for r in c.execute("SELECT id, nome FROM disciplinas")}
        assuntos = {}
        for registro in dados["questoes"]:
            disciplina, assunto = registro["disciplina"], registro["assunto"]
            if disciplina not in disciplinas:
                disciplinas[disciplina] = c.execute("""
                    INSERT INTO disciplinas (nome, ordem)
                    SELECT ?, COALESCE(MAX(ordem), 0) + 1 FROM disciplinas
                """, (disciplina,)).lastrowid
            did = disciplinas[disciplina]
            chave = (did, assunto)
            if chave not in assuntos:
                c.execute("""
                    INSERT OR IGNORE INTO assuntos (disciplina_id, nome, ordem)
                    SELECT ?, ?, COALESCE(MAX(ordem), 0) + 1 FROM assuntos WHERE disciplina_id=?
                """, (did, assunto, did))
                assuntos[chave] = c.execute("""
                    SELECT id FROM assuntos WHERE disciplina_id=? AND nome=? AND pai_id IS NULL
                """, (did, assunto)).fetchone()[0]
            anulada = registro["anulada"]
            questao = Questao(
                tipo="multipla_escolha", enunciado=registro["enunciado"],
                alternativas=registro["alternativas"], gabarito=registro["gabarito"],
                banca=dados["banca"], concurso=dados["concurso"], cargo=dados["cargo"],
                ano=dados["ano"], referencia=registro["referencia"],
                assunto_ids=[assuntos[chave]], arquivada=anulada,
                observacoes="Anulada no gabarito oficial final." if anulada else None,
                tags=[dados["tag"]] + (["Anulada"] if anulada else []),
            )
            servico._inserir_questao(c, servico._preparar(questao))
