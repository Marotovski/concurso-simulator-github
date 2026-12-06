from datetime import date
from unittest.mock import patch

from models.question import FiltroQuestoes
from services.solve_service import SolveService
from services.statistics_service import StatisticsService, agregar_periodo, faixas_atividade, por_dia_da_semana
from tests.base import BaseTeste


class TesteEstatisticas(BaseTeste):
    def test_historico_individual_preserva_letras_e_oculta_correcao_pendente(self):
        qid = self.q.criar_questao(self.questao())
        resolver = SolveService(self.db, self.q)
        estat = StatisticsService(self.q)
        with patch("services.solve_service.random.shuffle", side_effect=list.reverse):
            sessao = resolver.iniciar("sem_consulta", [], 1, embaralhar=True)
        resolver.responder(sessao, 1, "E", 30)
        anterior = estat.historico_questao(qid, 1)[0]
        self.assertEqual((anterior["resposta"], anterior["gabarito"], anterior["correta"]), ("E", None, None))
        self.assertEqual(estat.resumos_questoes([qid])[qid].pendentes, 1)

        resolver.finalizar(sessao)
        q = self.q.obter_questao(qid)
        q.gabarito = "B"
        self.q.atualizar_questao(q)
        depois = estat.historico_questao(qid, 1)[0]
        self.assertEqual((depois["resposta"], depois["gabarito"], depois["correta"]), ("E", "E", 1))
        r = estat.resumos_questoes([qid])[qid]
        self.assertEqual((r.respondidas, r.acertos, r.erros, r.pendentes), (1, 1, 0, 0))

    def test_escala_adapta_as_contagens_e_separa_pico_isolado(self):
        faixas = faixas_atividade([0] * 10 + [100] * 29 + [1000])
        self.assertEqual(faixas, [(0, 0, 0), (4, 1, 100), (5, 101, None)])
        volumes = list(range(26, 66)) + [1000]
        com_pico = faixas_atividade(volumes)
        sem_pico = faixas_atividade(volumes[:-1])
        self.assertEqual(len(com_pico), len(sem_pico))
        self.assertTrue(all(abs(a[2] - b[2]) <= 1 for a, b in zip(com_pico[:-1], sem_pico[:-1])))
        self.assertEqual(faixas_atividade([0, 0]), [(0, 0, 0)])

    def test_atividade_nao_revela_resultado_pendente_e_filtros_sao_combinados(self):
        filho = self.s.criar_assunto(self.trib.id, "ISS", pai_id=self.geral_trib)
        qid = self.q.criar_questao(self.questao(assunto_ids=[filho], tags=["Treino"]))
        resolver = SolveService(self.db, self.q)
        sem = resolver.iniciar("sem_consulta", [], 1)
        resolver.responder(sem, 1, "A", 60, "alta")
        com = resolver.iniciar("com_consulta", [], 1)
        resolver.responder(com, 1, "B", 120, "baixa")
        resolver.finalizar(com)
        with self.db.conectar() as c:
            c.execute("UPDATE tentativas SET respondida_em='2026-06-01T23:59:59' WHERE sessao_id=?", (sem,))
            c.execute("UPDATE tentativas SET respondida_em='2026-06-02T00:00:00' WHERE sessao_id=?", (com,))

        estat = StatisticsService(self.q)
        inicio, fim = date(2026, 6, 1), date(2026, 6, 2)
        filtro = FiltroQuestoes(disciplina_id=self.trib.id, assunto_ids=[self.geral_trib],
                                texto="fato gerador", tag="treino", ano=2019, arquivadas=None)
        p = estat.painel(filtro, inicio, fim)
        self.assertEqual((p.total.respondidas, p.total.corrigidas, p.total.pendentes), (1, 0, 1))
        self.assertIsNone(p.total.taxa)
        self.assertEqual(estat.painel(filtro, inicio, inicio, modo=None).total.respondidas, 1)

        resolver.finalizar(sem)
        self.q.definir_arquivada(qid, True)
        p = estat.painel(filtro, inicio, fim, modo=None)
        self.assertEqual((p.total.respondidas, p.total.acertos, p.total.erros), (2, 1, 1))
        self.assertEqual((p.unicas, p.melhor_sequencia, p.minutos), (1, 2, 3))
        self.assertEqual(p.assuntos[filho].taxa, 0.5)
        self.assertEqual(p.volume_por_materia, {self.trib.id: 2})
        self.assertEqual(p.dificuldades["medio"].segundos, 180)
        self.assertEqual((p.confiancas["alta"].taxa, p.confiancas["baixa"].taxa), (1.0, 0.0))
        self.assertEqual((p.por_questao[qid].primeira, p.por_questao[qid].ultima), (True, False))
        self.assertEqual(por_dia_da_semana(p.dias, inicio, fim)[0][:2], (1, 1))
        self.assertEqual(agregar_periodo(p.dias, inicio, fim, "Semanal")[inicio].taxa, 0.5)
        filtro.arquivadas = False
        self.assertEqual(estat.painel(filtro, inicio, fim, modo=None).total.respondidas, 0)
