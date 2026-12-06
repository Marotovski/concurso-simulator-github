"""Infra comum dos testes: banco temporário já migrado."""
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from database.connection import Database
from database.migrations import migrar
from models.question import Questao
from services.question_service import QuestionService
from services.subject_service import SubjectService


class BaseTeste(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="bq_test_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.caminho = self.tmp / "banco.db"
        migrar(self.caminho, self.tmp / "backups")
        self.db = Database(self.caminho)
        self.q = QuestionService(self.db, self.tmp)
        self.s = SubjectService(self.db)
        self.disc = {d.nome: d for d in self.s.arvore()}
        self.trib = self.disc["Direito Tributário"]
        self.geral_trib = self.trib.assuntos[0].id  # assunto "Geral"
        self.geral_const = self.disc["Direito Constitucional"].assuntos[0].id

    def questao(self, **kw) -> Questao:
        base = dict(
            tipo="multipla_escolha", enunciado="Qual é o fato gerador do ISS?",
            alternativas=["Prestação de serviço", "Circulação de mercadoria",
                          "Propriedade predial", "Renda", "Importação"],
            gabarito="A", assunto_ids=[self.geral_trib], banca="FCC", ano=2019,
        )
        base.update(kw)
        return Questao(**base)

    def sql(self, consulta, params=()):
        conn = sqlite3.connect(self.caminho)
        try:
            return conn.execute(consulta, params).fetchall()
        finally:
            conn.close()
