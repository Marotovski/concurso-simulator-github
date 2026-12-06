import sqlite3
import tempfile
import unittest
from pathlib import Path

from database import migrations
from database.migrations import ErroMigracao, listar_migracoes, migrar, versao_atual
from tests.base import BaseTeste


class TesteMigracoes(BaseTeste):
    def test_cria_esquema_e_estrutura_inicial(self):
        self.assertEqual(versao_atual(self.caminho), len(listar_migracoes()))
        nomes = [r[0] for r in self.sql("SELECT nome FROM disciplinas ORDER BY ordem")]
        self.assertEqual(len(nomes), 14)
        self.assertEqual(nomes[0], "Direito Tributário")
        self.assertEqual(nomes[-1], "Raciocínio Lógico")
        # cada disciplina nasce com um assunto "Geral"
        self.assertEqual(self.sql("SELECT COUNT(*) FROM assuntos")[0][0], 14)

    def test_idempotente(self):
        self.assertEqual(migrar(self.caminho, self.tmp / "backups"), [])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM disciplinas")[0][0], 14)

    def test_banco_mais_novo_que_o_codigo_e_recusado(self):
        conn = sqlite3.connect(self.caminho)
        conn.execute("PRAGMA user_version = 99")
        conn.close()
        with self.assertRaises(ErroMigracao):
            migrar(self.caminho)

    def test_migracao_nova_faz_copia_de_seguranca_e_preserva_dados(self):
        self.q.criar_questao(self.questao())
        # simula futura migração 002 num diretório de migrações temporário
        mig = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(mig, ignore_errors=True))
        for v, arq in listar_migracoes():
            (mig / arq.name).write_text(arq.read_text(encoding="utf-8"), encoding="utf-8")
        atual = len(listar_migracoes())
        (mig / f"{atual + 1:03d}_teste.sql").write_text("ALTER TABLE questoes ADD COLUMN extra TEXT;")
        self.assertEqual(migrar(self.caminho, self.tmp / "backups", mig), [atual + 1])
        self.assertEqual(versao_atual(self.caminho), atual + 1)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM questoes")[0][0], 1)
        copias = list((self.tmp / "backups").glob(f"pre_migracao_v{atual}_*.db"))
        self.assertEqual(len(copias), 1)

    def test_migracao_com_erro_nao_altera_nada(self):
        mig = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(mig, ignore_errors=True))
        for v, arq in listar_migracoes():
            (mig / arq.name).write_text(arq.read_text(encoding="utf-8"), encoding="utf-8")
        atual = len(listar_migracoes())
        (mig / f"{atual + 1:03d}_ruim.sql").write_text(
            "CREATE TABLE nova (id INTEGER); INSERT INTO tabela_inexistente VALUES (1);")
        with self.assertRaises(ErroMigracao):
            migrar(self.caminho, self.tmp / "backups", mig)
        self.assertEqual(versao_atual(self.caminho), atual)
        self.assertEqual(
            self.sql("SELECT name FROM sqlite_master WHERE name = 'nova'"), [])

    def test_migracao_python_e_atomica(self):
        mig = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(mig, ignore_errors=True))
        for v, arq in listar_migracoes():
            (mig / arq.name).write_text(arq.read_text(encoding="utf-8"), encoding="utf-8")
        atual = len(listar_migracoes())
        (mig / f"{atual + 1:03d}_py_ruim.py").write_text(
            "def aplicar(conn):\n"
            "    conn.execute(\"UPDATE disciplinas SET nome = 'ALTERADA'\")\n"
            "    raise RuntimeError('falha no meio')\n")
        with self.assertRaises(ErroMigracao):
            migrar(self.caminho, self.tmp / "backups", mig)
        self.assertEqual(versao_atual(self.caminho), atual)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM disciplinas WHERE nome = 'ALTERADA'")[0][0], 0)

    def test_atualizacao_de_banco_antigo_preenche_texto_de_comparacao(self):
        """Simula o banco que você já tem (versão 1) sendo atualizado."""
        import shutil
        so_v1 = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(so_v1, ignore_errors=True))
        v1 = listar_migracoes()[0][1]
        shutil.copy(v1, so_v1 / v1.name)
        antigo = self.tmp / "antigo.db"
        migrar(antigo, None, so_v1)
        conn = sqlite3.connect(antigo)
        conn.execute("INSERT INTO questoes (tipo, enunciado, gabarito, hash_enunciado, texto_busca)"
                     " VALUES ('multipla_escolha', 'Qual é o tributo?', 'A', 'h', 'x')")
        conn.executemany("INSERT INTO alternativas (questao_id, letra, texto) VALUES (1, ?, ?)",
                         [("A", "Prestação"), ("B", "Multa")])
        conn.commit(); conn.close()
        n = len(listar_migracoes())
        self.assertEqual(migrar(antigo, self.tmp / "backups"), list(range(2, n + 1)))
        conn = sqlite3.connect(antigo)
        valor = conn.execute("SELECT texto_comparacao FROM questoes").fetchone()[0]
        conn.close()
        self.assertEqual(valor, "qual e o tributo prestacao multa")
        self.assertEqual(len(list((self.tmp / "backups").glob("pre_migracao_v1_*.db"))), 1)


if __name__ == "__main__":
    unittest.main()
