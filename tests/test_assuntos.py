import sqlite3
import unittest

from models.question import FiltroQuestoes
from services.erros import ErroNegocio
from tests.base import BaseTeste


class TesteEstrutura(BaseTeste):
    def test_criar_e_limite_de_dois_niveis(self):
        a = self.s.criar_assunto(self.trib.id, "ISS")
        sub = self.s.criar_assunto(self.trib.id, "Base de cálculo", pai_id=a)
        with self.assertRaises(ErroNegocio):
            self.s.criar_assunto(self.trib.id, "Terceiro nível", pai_id=sub)
        with self.assertRaises(ErroNegocio):  # pai de outra disciplina
            self.s.criar_assunto(self.disc["Auditoria"].id, "X", pai_id=a)

    def test_nomes_duplicados_e_vazios(self):
        self.s.criar_assunto(self.trib.id, "ISS")
        with self.assertRaises(ErroNegocio):
            self.s.criar_assunto(self.trib.id, "iss")
        with self.assertRaises(ErroNegocio):
            self.s.criar_assunto(self.trib.id, "   ")
        with self.assertRaises(ErroNegocio):
            self.s.criar_disciplina("direito tributário")
        with self.assertRaises(ErroNegocio):
            self.s.criar_assunto(self.trib.id, "Ok", peso=9)

    def test_criar_editar_disciplina(self):
        did = self.s.criar_disciplina("Direito Empresarial", peso=2)
        self.s.editar_disciplina(did, "Direito Comercial", 4)
        d = [x for x in self.s.arvore() if x.id == did][0]
        self.assertEqual((d.nome, d.peso), ("Direito Comercial", 4))
        self.s.excluir_disciplina(did)  # vazia: pode
        self.assertNotIn(did, [x.id for x in self.s.arvore()])

    def test_nao_exclui_disciplina_com_assuntos(self):
        with self.assertRaises(ErroNegocio):
            self.s.excluir_disciplina(self.trib.id)

    def test_banco_impede_exclusao_direta_com_questoes(self):
        """A trava existe no próprio banco, não só no código."""
        self.q.criar_questao(self.questao())
        conn = sqlite3.connect(self.caminho)
        conn.execute("PRAGMA foreign_keys = ON")
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM assuntos WHERE id = ?", (self.geral_trib,))
        conn.close()

    def test_mover_assunto_de_disciplina_preserva_questoes(self):
        a = self.s.criar_assunto(self.trib.id, "Princípios")
        sub = self.s.criar_assunto(self.trib.id, "Legalidade", pai_id=a)
        qid = self.q.criar_questao(self.questao(assunto_ids=[sub]))
        const = self.disc["Direito Constitucional"].id
        self.s.mover_assunto(a, const)
        self.assertEqual(self.s.obter_assunto(sub).disciplina_id, const)  # filho acompanha
        self.assertEqual(self.q.obter_questao(qid).assunto_ids, [sub])
        achadas = self.q.listar_questoes(FiltroQuestoes(disciplina_id=const))
        self.assertEqual([r["id"] for r in achadas], [qid])
        self.assertEqual(self.q.listar_questoes(FiltroQuestoes(disciplina_id=self.trib.id)), [])

    def test_mover_regras(self):
        a = self.s.criar_assunto(self.trib.id, "A")
        b = self.s.criar_assunto(self.trib.id, "B")
        self.s.criar_assunto(self.trib.id, "A1", pai_id=a)
        with self.assertRaises(ErroNegocio):   # A tem filhos: não vira subassunto
            self.s.mover_assunto(a, self.trib.id, novo_pai_id=b)
        with self.assertRaises(ErroNegocio):   # pai de si mesmo
            self.s.mover_assunto(b, self.trib.id, novo_pai_id=b)
        self.s.mover_assunto(b, self.trib.id, novo_pai_id=a)  # B sem filhos: ok
        self.assertEqual(self.s.obter_assunto(b).pai_id, a)

    def test_excluir_assunto_com_questoes_e_mesclar(self):
        a = self.s.criar_assunto(self.trib.id, "Velho")
        qid = self.q.criar_questao(self.questao(assunto_ids=[a, self.geral_trib]))
        with self.assertRaises(ErroNegocio):
            self.s.excluir_assunto(a)
        self.s.mesclar_assunto(a, self.geral_trib)  # destino já ligado: sem erro/duplicata
        self.assertEqual(self.q.obter_questao(qid).assunto_ids, [self.geral_trib])
        with self.assertRaises(ErroNegocio):
            self.s.obter_assunto(a)
        vazio = self.s.criar_assunto(self.trib.id, "Vazio")
        self.s.excluir_assunto(vazio)

    def test_contagem_na_arvore_ignora_arquivadas(self):
        q1 = self.q.criar_questao(self.questao())
        self.q.criar_questao(self.questao(enunciado="Outra questão qualquer"))
        self.q.definir_arquivada(q1, True)
        d = [x for x in self.s.arvore() if x.id == self.trib.id][0]
        self.assertEqual(d.total_questoes, 1)
        self.assertEqual(d.assuntos[0].total_questoes, 1)

    def test_rotulos(self):
        a = self.s.criar_assunto(self.trib.id, "ISS")
        sub = self.s.criar_assunto(self.trib.id, "Fato gerador", pai_id=a)
        r = self.s.rotulos_assuntos()
        self.assertEqual(r[sub], "Direito Tributário › ISS › Fato gerador")


if __name__ == "__main__":
    unittest.main()
