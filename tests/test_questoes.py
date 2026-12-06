import unittest

from models.question import FiltroQuestoes
from services.erros import ErroNegocio, ErroValidacao
from tests.base import BaseTeste


class TesteCadastro(BaseTeste):
    def test_cadastrar_e_ler(self):
        qid = self.q.criar_questao(self.questao(tags=["ISS", "iss", "municipal"],
                                                concurso="Campinas 2019", dificuldade="facil"))
        q = self.q.obter_questao(qid)
        self.assertEqual(q.gabarito, "A")
        self.assertEqual(len(q.alternativas), 5)
        self.assertEqual(q.banca, "FCC")
        self.assertEqual(q.tags, ["ISS", "municipal"])  # sem duplicar por caixa
        self.assertEqual(q.dificuldade, "facil")
        self.assertEqual(q.assunto_ids, [self.geral_trib])
        self.assertTrue(q.criado_em)

    def test_verdadeiro_falso_e_discursiva_sem_alternativas(self):
        vf = self.q.criar_questao(self.questao(tipo="verdadeiro_falso", enunciado="O ISS é municipal.",
                                               alternativas=["lixo"], gabarito="v"))
        self.assertEqual(self.q.obter_questao(vf).gabarito, "V")
        self.assertEqual(self.q.obter_questao(vf).alternativas, [])
        d = self.q.criar_questao(self.questao(tipo="discursiva", enunciado="Disserte sobre o ISS.",
                                              alternativas=[], gabarito=None))
        self.assertIsNone(self.q.obter_questao(d).gabarito)

    def test_validacoes(self):
        casos = [
            self.questao(enunciado="   "),
            self.questao(assunto_ids=[]),
            self.questao(gabarito="Z"),
            self.questao(gabarito=None),
            self.questao(alternativas=["só uma"], gabarito="A"),
            self.questao(alternativas=["a", "", "c"], gabarito="A"),
            self.questao(tipo="verdadeiro_falso", gabarito="A"),
            self.questao(tipo="invalido"),
            self.questao(ano=1800),
            self.questao(url_origem="ftp://x"),
            self.questao(dificuldade="impossivel"),
        ]
        for q in casos:
            with self.assertRaises(ErroValidacao, msg=q):
                self.q.criar_questao(q)
        with self.assertRaises(ErroValidacao):
            self.q.criar_questao(self.questao(assunto_ids=[99999]))
        self.assertEqual(self.q.contar_questoes(), 0)  # nada foi gravado

    def test_alternativas_finais_vazias_sao_ignoradas(self):
        qid = self.q.criar_questao(self.questao(alternativas=["a", "b", "c", "", ""], gabarito="C"))
        self.assertEqual(self.q.obter_questao(qid).alternativas, ["a", "b", "c"])

    def test_edicao(self):
        qid = self.q.criar_questao(self.questao())
        q = self.q.obter_questao(qid)
        q.enunciado = "Enunciado revisado"
        q.gabarito = "B"
        q.alternativas = ["x", "y", "z"]
        q.tags = ["novo"]
        q.assunto_ids = [self.geral_trib, self.geral_const]
        q.banca = "Cebraspe"
        self.q.atualizar_questao(q)
        r = self.q.obter_questao(qid)
        self.assertEqual((r.enunciado, r.gabarito, r.alternativas, r.tags, r.banca),
                         ("Enunciado revisado", "B", ["x", "y", "z"], ["novo"], "Cebraspe"))
        self.assertEqual(sorted(r.assunto_ids), sorted([self.geral_trib, self.geral_const]))
        self.assertEqual(r.criado_em, self.q.obter_questao(qid).criado_em)
        self.assertEqual(self.q.contar_questoes(), 1)

    def test_editar_sem_mudar_enunciado_nao_acusa_duplicata_de_si_mesma(self):
        qid = self.q.criar_questao(self.questao())
        q = self.q.obter_questao(qid)
        q.comentario = "Comentário novo"
        self.q.atualizar_questao(q)  # não deve levantar
        self.assertEqual(self.q.obter_questao(qid).comentario, "Comentário novo")

    def test_arquivar_nao_apaga(self):
        qid = self.q.criar_questao(self.questao())
        self.q.definir_arquivada(qid, True)
        self.assertEqual(self.q.contar_questoes(), 0)
        self.assertEqual(self.q.contar_questoes(FiltroQuestoes(arquivadas=True)), 1)
        self.assertTrue(self.q.obter_questao(qid).arquivada)
        self.q.definir_arquivada(qid, False)
        self.assertEqual(self.q.contar_questoes(), 1)


class TesteSimilaridade(BaseTeste):
    ENUNCIADO = ("Considerando o conceito de tributo estabelecido pelo Código Tributário "
                 "Nacional, assinale a alternativa correta:")
    ALTS = ["Prestação pecuniária compulsória, em moeda, que não constitua sanção de ato ilícito",
            "Receita derivada facultativa instituída por contrato",
            "Pagamento voluntário ao Estado", "Multa por infração administrativa",
            "Doação feita ao ente público"]

    def setUp(self):
        super().setUp()
        self.base = self.q.criar_questao(self.questao(enunciado=self.ENUNCIADO, alternativas=self.ALTS))

    def similares(self, **kw):
        return self.q.buscar_similares(self.questao(**kw))

    def test_mesmo_enunciado_generico_com_alternativas_diferentes_nao_e_parecida(self):
        """O caso real: enunciado padrão, mas questão diferente."""
        outra = ["Imposto incide sobre a renda", "Taxa pelo poder de polícia",
                 "Contribuição de melhoria", "Empréstimo compulsório", "Isenção"]
        self.assertEqual(self.similares(enunciado=self.ENUNCIADO, alternativas=outra), [])

    def test_mesma_questao_reescrita_e_parecida(self):
        r = self.similares(enunciado="Considerando o conceito de tributo do CTN, assinale a correta.",
                           alternativas=[a.upper() for a in self.ALTS])
        self.assertEqual([x.id for x in r], [self.base])
        self.assertGreaterEqual(r[0].similaridade, 0.7)

    def test_identica_tem_100_por_cento(self):
        r = self.similares(enunciado=self.ENUNCIADO, alternativas=self.ALTS)
        self.assertAlmostEqual(r[0].similaridade, 1.0)

    def test_nao_parecida(self):
        self.assertEqual(self.similares(enunciado="Princípio da anterioridade nonagesimal"), [])

    def test_ignora_a_propria_questao_na_edicao(self):
        q = self.q.obter_questao(self.base)
        self.assertEqual(self.q.buscar_similares(q, ignorar_id=self.base), [])

    def test_nunca_bloqueia_o_cadastro(self):
        b = self.q.criar_questao(self.questao(enunciado=self.ENUNCIADO, alternativas=self.ALTS))
        self.assertNotEqual(b, self.base)

    def test_inclui_arquivadas_e_exclui_mescladas(self):
        self.q.definir_arquivada(self.base, True)
        r = self.similares(enunciado=self.ENUNCIADO, alternativas=self.ALTS)
        self.assertTrue(r[0].arquivada)
        dup = self.q.criar_questao(self.questao(enunciado=self.ENUNCIADO, alternativas=self.ALTS))
        self.q.mesclar_questoes(self.base, dup)
        self.assertEqual([x.id for x in self.similares(enunciado=self.ENUNCIADO,
                                                         alternativas=self.ALTS)], [self.base])


class TesteMesclagem(BaseTeste):
    def setUp(self):
        super().setUp()
        self.a = self.q.criar_questao(self.questao(
            enunciado="Questão A sobre ISS", tags=["iss"], comentario="Comentário da A"))
        self.b = self.q.criar_questao(self.questao(
            enunciado="Questão B sobre ISS", assunto_ids=[self.geral_const], tags=["municipal"],
            comentario="Comentário da B", concurso="Campinas 2019", cargo="Auditor",
            observacoes="Obs da B", banca="Cebraspe"))
        self.q.adicionar_anexo(self.b, "figura.png", b"x")

    def test_une_dados_sem_perder_nada(self):
        self.q.mesclar_questoes(self.a, self.b)
        a = self.q.obter_questao(self.a)
        self.assertEqual(sorted(a.assunto_ids), sorted([self.geral_trib, self.geral_const]))
        self.assertEqual(a.tags, ["iss", "municipal"])
        self.assertEqual(len(a.anexos), 1)
        self.assertTrue(self.q.caminho_anexo(a.anexos[0]).exists())
        self.assertEqual((a.concurso, a.cargo, a.observacoes), ("Campinas 2019", "Auditor", "Obs da B"))
        self.assertEqual(a.banca, "FCC")  # a mantida prevalece quando já tinha valor
        self.assertIn("Comentário da A", a.comentario)
        self.assertIn("[Da questão #%d]\nComentário da B" % self.b, a.comentario)

    def test_descartada_fica_arquivada_e_apontando_para_a_mantida(self):
        self.q.mesclar_questoes(self.a, self.b)
        b = self.q.obter_questao(self.b)  # continua existindo
        self.assertTrue(b.arquivada)
        self.assertEqual(b.mesclada_em_id, self.a)
        self.assertEqual(self.q.contar_questoes(), 1)

    def test_busca_encontra_texto_vindo_da_outra(self):
        self.q.mesclar_questoes(self.a, self.b)
        ids = [r["id"] for r in self.q.listar_questoes(FiltroQuestoes(texto="Campinas"))]
        self.assertEqual(ids, [self.a])

    def test_regras(self):
        with self.assertRaises(ErroNegocio):
            self.q.mesclar_questoes(self.a, self.a)
        with self.assertRaises(ErroNegocio):
            self.q.mesclar_questoes(self.a, 9999)
        self.q.mesclar_questoes(self.a, self.b)
        with self.assertRaises(ErroNegocio):  # já mesclada
            self.q.mesclar_questoes(self.a, self.b)
        with self.assertRaises(ErroNegocio):  # não pode ser restaurada
            self.q.definir_arquivada(self.b, False)

    def test_avisa_quando_gabaritos_diferem(self):
        c = self.q.criar_questao(self.questao(enunciado="Questão C", gabarito="B"))
        avisos = self.q.mesclar_questoes(self.a, c)
        self.assertEqual(len(avisos), 1)
        self.assertEqual(self.q.obter_questao(self.a).gabarito, "A")

    def test_mesclar_e_atomico(self):
        """Se algo falhar no meio, nada muda."""
        antes = self.q.obter_questao(self.a)
        with self.assertRaises(ErroNegocio):
            self.q.mesclar_questoes(self.a, 9999)
        self.assertEqual(self.q.obter_questao(self.a), antes)


class TesteFiltros(BaseTeste):
    def setUp(self):
        super().setUp()
        sub = self.s.criar_assunto(self.trib.id, "ISS")
        self.sub = self.s.criar_assunto(self.trib.id, "Fato gerador", pai_id=sub)
        self.iss = sub
        self.q1 = self.q.criar_questao(self.questao(
            enunciado="Imposto sobre serviços: competência municipal", assunto_ids=[self.sub],
            dificuldade="facil", tags=["iss"], ano=2019))
        self.q2 = self.q.criar_questao(self.questao(
            enunciado="Princípio da legalidade na Administração", assunto_ids=[self.geral_const],
            banca="Vunesp", dificuldade="dificil", ano=2021))
        self.q3 = self.q.criar_questao(self.questao(
            enunciado="Questão em dois assuntos", assunto_ids=[self.geral_trib, self.geral_const]))

    def ids(self, **kw):
        return sorted(r["id"] for r in self.q.listar_questoes(FiltroQuestoes(**kw), limite=100))

    def test_por_disciplina(self):
        self.assertEqual(self.ids(disciplina_id=self.trib.id), sorted([self.q1, self.q3]))
        const = self.disc["Direito Constitucional"].id
        self.assertEqual(self.ids(disciplina_id=const), sorted([self.q2, self.q3]))

    def test_assunto_inclui_subassuntos(self):
        self.assertEqual(self.ids(assunto_ids=[self.iss]), [self.q1])
        self.assertEqual(self.ids(assunto_ids=[self.sub]), [self.q1])

    def test_banca_dificuldade_ano_tipo_tag(self):
        vunesp = [b["id"] for b in self.q.listar_bancas() if b["nome"] == "Vunesp"][0]
        self.assertEqual(self.ids(banca_id=vunesp), [self.q2])
        self.assertEqual(self.ids(dificuldade="facil"), [self.q1])
        self.assertEqual(self.ids(ano=2021), [self.q2])
        self.assertEqual(self.ids(tipo="discursiva"), [])
        self.assertEqual(self.ids(tag="ISS"), [self.q1])

    def test_busca_sem_acento_e_sem_caixa(self):
        self.assertEqual(self.ids(texto="SERVICOS competencia"), [self.q1])
        self.assertEqual(self.ids(texto="administração"), [self.q2])
        self.assertEqual(self.ids(texto="inexistente"), [])

    def test_paginacao(self):
        todas = self.q.listar_questoes(limite=100)
        p1 = self.q.listar_questoes(limite=2, deslocamento=0)
        p2 = self.q.listar_questoes(limite=2, deslocamento=2)
        self.assertEqual([r["id"] for r in p1 + p2], [r["id"] for r in todas])
        self.assertEqual(self.q.contar_questoes(), 3)

    def test_listagem_mostra_disciplinas_sem_duplicar(self):
        r = [x for x in self.q.listar_questoes(limite=100) if x["id"] == self.q3][0]
        self.assertEqual(sorted(r["disciplinas"].split(",")),
                         ["Direito Constitucional", "Direito Tributário"])


class TesteAnexos(BaseTeste):
    def test_ciclo_completo(self):
        qid = self.q.criar_questao(self.questao())
        aid = self.q.adicionar_anexo(qid, "Gráfico 1.png", b"\x89PNG fake")
        anexo = self.q.obter_questao(qid).anexos[0]
        arq = self.q.caminho_anexo(anexo)
        self.assertTrue(arq.exists())
        self.assertTrue(anexo.caminho.startswith("anexos/"))  # relativo = portável
        self.q.remover_anexo(aid)
        self.assertFalse(arq.exists())
        self.assertEqual(self.q.obter_questao(qid).anexos, [])

    def test_rejeita_extensao_e_vazio(self):
        qid = self.q.criar_questao(self.questao())
        with self.assertRaises(ErroNegocio):
            self.q.adicionar_anexo(qid, "virus.exe", b"x")
        with self.assertRaises(ErroNegocio):
            self.q.adicionar_anexo(qid, "a.png", b"")

    def test_rejeita_caminho_fora_da_pasta_de_dados(self):
        from models.question import Anexo
        with self.assertRaises(ErroNegocio):
            self.q.caminho_anexo(Anexo(1, "x", "../../etc/passwd"))


if __name__ == "__main__":
    unittest.main()
