"""Histórico fictício para demonstrar o painel sem tocar no banco pessoal."""
from __future__ import annotations

import calendar
import json
import random
from datetime import date, datetime, time, timedelta

from database.connection import Database
from database.migrations import migrar
from models.question import Questao
from services.question_service import QuestionService
from services.statistics_service import intervalo_dias
from services.subject_service import SubjectService

MATERIAS = {
    "Direito Tributário": ("Crédito tributário", "Impostos", "Imunidades"),
    "Língua Portuguesa": ("Interpretação de texto", "Sintaxe", "Crase"),
    "Direito Administrativo": ("Atos administrativos", "Poderes administrativos", "Licitações"),
    "Direito Constitucional": ("Organização do Estado", "Direitos fundamentais", "Controle de constitucionalidade"),
    "Contabilidade Geral": ("Patrimônio", "Escrituração", "Demonstrações contábeis"),
}


def seis_meses_antes(dia: date) -> date:
    ano, mes = divmod(dia.year * 12 + dia.month - 7, 12)
    return date(ano, mes + 1, min(dia.day, calendar.monthrange(ano, mes + 1)[1]))


def gerar_demonstracao(caminho, fim: date):
    migrar(caminho)
    db = Database(caminho)
    svc = QuestionService(db, caminho.parent)
    arvore = {d.nome: d.id for d in SubjectService(db).arvore()}
    rng = random.Random(42673)
    rng_confianca = random.Random(36071)
    inicio = seis_meses_antes(fim) + timedelta(days=1)
    n_dias = (fim - inicio).days + 1
    grupos = []
    with db.conectar() as c:
        for materia, topicos in MATERIAS.items():
            conjunto = []
            for topico in topicos:
                aid = c.execute("INSERT INTO assuntos(disciplina_id,nome) VALUES (?,?)",
                                (arvore[materia], topico)).lastrowid
                for i in range(24):
                    dificuldade = ("facil", "medio", "medio", "dificil")[i % 4]
                    tipo = "verdadeiro_falso" if i % 11 == 0 else "multipla_escolha"
                    q = Questao(tipo=tipo, enunciado=f"Questão fictícia de {topico} — item {i + 1}.",
                               gabarito="V" if tipo == "verdadeiro_falso" else "A",
                               alternativas=[] if tipo == "verdadeiro_falso" else ["Opção 1", "Opção 2", "Opção 3"],
                               assunto_ids=[aid], dificuldade=dificuldade, ano=2023 + i % 3,
                               banca=("Banca fictícia Alfa", "Banca fictícia Beta")[i % 2],
                               tags=["Demonstração", ("Fundamentos", "Aplicação")[i % 2]])
                    qid = svc._inserir_questao(c, svc._preparar(q))
                    conjunto.append((qid, q.gabarito, dificuldade, i % 3))
            grupos.append((materia, conjunto))

        estudados = 0
        repeticoes: dict[int, int] = {}
        for i, dia in enumerate(intervalo_dias(inicio, fim)):
            if i % 47 in (18, 19, 20) or rng.random() < (0.28 if dia.weekday() >= 5 else 0.09):
                continue
            idx = estudados % len(grupos)
            materia, conjunto = grupos[idx]
            estudados += 1
            fase = i / max(1, n_dias - 1)
            modo = "com_consulta" if rng.random() < (0.21 - 0.09 * fase) else "sem_consulta"
            quantidade = min(len(conjunto), max(4, round(rng.gauss(14 + 7 * fase, 6))))
            if rng.random() < 0.08:
                quantidade = rng.randint(3, 8)
            inicio_sessao = datetime.combine(dia, time(rng.randint(8, 20), rng.randint(0, 30)))
            atual = inicio_sessao
            sid = c.execute("INSERT INTO sessoes(modo,iniciada_em,filtros_json) VALUES (?,?,?)",
                            (modo, inicio_sessao.isoformat(), json.dumps({"demonstracao": True}))).lastrowid
            variacao = rng.gauss(0, 0.04)
            for ordem, (qid, gabarito, dificuldade, topico) in enumerate(rng.sample(conjunto, quantidade), 1):
                revisoes = repeticoes.get(qid, 0)
                repeticoes[qid] = revisoes + 1
                base = (0.43, 0.60, 0.51, 0.54, 0.39)[idx]
                ajuste = {"facil": 0.10, "medio": 0, "dificil": -0.12}[dificuldade]
                chance = base + 0.31 * fase ** 0.85 + ajuste - 0.045 * topico + variacao
                chance += min(0.055, revisoes * 0.011) + (0.10 if modo == "com_consulta" else 0)
                correta = rng.random() < min(0.97, max(0.15, chance))
                percepcao = chance + rng_confianca.gauss(0, 0.12)
                confianca = ("alta" if percepcao >= 0.72 else "media" if percepcao >= 0.50 else "baixa")
                if rng_confianca.random() < 0.14:
                    confianca = None
                resposta = gabarito if correta else ("F" if gabarito == "V" else rng.choice("BC"))
                segundos = max(15, round(rng.gauss(100 - 24 * fase - ajuste * 130, 23)))
                atual += timedelta(seconds=segundos)
                c.execute("""INSERT INTO sessao_questoes(sessao_id,ordem,questao_id,disciplina)
                             VALUES (?,?,?,?)""", (sid, ordem, qid, materia))
                c.execute("""INSERT INTO tentativas(questao_id,sessao_id,ordem,respondida_em,resposta,
                             correta,gabarito_na_epoca,tempo_segundos,confianca) VALUES (?,?,?,?,?,?,?,?,?)""",
                          (qid, sid, ordem, atual.isoformat(), resposta, int(correta), gabarito, segundos, confianca))
            c.execute("UPDATE sessoes SET finalizada_em=? WHERE id=?", (atual.isoformat(), sid))
    return db
