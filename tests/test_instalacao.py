import sqlite3
import tempfile
import unittest
from pathlib import Path

import config
from services.instalacao import preparar_instalacao


class TesteInstalacao(unittest.TestCase):
    def test_exemplo_contem_so_o_caderno_e_nao_substitui_instalacao(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp) / "exemplo"
            self.assertTrue(preparar_instalacao(base, com_exemplo=True))
            self.assertFalse(preparar_instalacao(base, com_exemplo=False))
            conn = sqlite3.connect(config.caminho_banco(base))
            try:
                resumo = conn.execute("""
                    SELECT count(*), sum(arquivada), count(DISTINCT concurso),
                           count(comentario), count(observacoes) FROM questoes
                """).fetchone()
                self.assertEqual(resumo, (40, 2, 1, 0, 2))
                self.assertEqual(conn.execute("SELECT count(*) FROM alternativas").fetchone()[0], 200)
                for tabela in ("tentativas", "sessoes", "anexos"):
                    self.assertEqual(conn.execute(f"SELECT count(*) FROM {tabela}").fetchone()[0], 0)
            finally:
                conn.close()

    def test_instalacao_vazia_nao_recebe_questoes_depois(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp) / "vazio"
            self.assertTrue(preparar_instalacao(base, com_exemplo=False))
            self.assertFalse(preparar_instalacao(base, com_exemplo=True))
            conn = sqlite3.connect(config.caminho_banco(base))
            try:
                self.assertEqual(conn.execute("SELECT count(*) FROM questoes").fetchone()[0], 0)
                self.assertEqual(conn.execute("SELECT count(*) FROM disciplinas").fetchone()[0], 14)
            finally:
                conn.close()
