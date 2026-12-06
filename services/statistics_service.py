"""Leitura e agregação de tentativas, sem dependência da interface."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
import json
from math import ceil

from models.question import FiltroQuestoes
from services.question_service import QuestionService
from services.solve_service import CORRECAO_PENDENTE, letra_exibida


@dataclass
class Contagem:
    respondidas: int = 0
    corrigidas: int = 0
    acertos: int = 0
    pendentes: int = 0
    segundos: int = 0

    @property
    def erros(self):
        return self.corrigidas - self.acertos

    @property
    def taxa(self):
        return self.acertos / self.corrigidas if self.corrigidas else None

    def registrar(self, correta, pendente=False, segundos=0):
        self.respondidas += 1
        self.pendentes += int(pendente)
        self.segundos += segundos
        if correta is not None:
            self.corrigidas += 1
            self.acertos += int(correta)

    def acumular(self, outra):
        self.respondidas += outra.respondidas
        self.corrigidas += outra.corrigidas
        self.acertos += outra.acertos
        self.pendentes += outra.pendentes
        self.segundos += outra.segundos


@dataclass
class QuestaoRespondida:
    enunciado: str
    respondidas: int = 0
    corrigidas: int = 0
    erros: int = 0
    primeira: bool | None = None
    ultima: bool | None = None

    def registrar(self, correta):
        self.respondidas += 1
        if correta is None:
            return
        if self.corrigidas == 0:
            self.primeira = correta
        self.ultima = correta
        self.corrigidas += 1
        self.erros += int(not correta)

    @property
    def acertos(self):
        return self.corrigidas - self.erros

    @property
    def taxa(self):
        return self.acertos / self.corrigidas if self.corrigidas else None


@dataclass
class Painel:
    total: Contagem
    dias: dict[date, Contagem]
    materias: dict[int, Contagem]
    assuntos: dict[int, Contagem]
    melhor_sequencia: int
    minutos: float
    unicas: int
    sessoes: int
    dificuldades: dict[str, Contagem]
    confiancas: dict[str, Contagem]
    volume_por_materia: dict[int | None, int]
    por_questao: dict[int, QuestaoRespondida]


def faixas_atividade(volumes):
    """Quartis dos dias ativos, com picos acima do percentil 95 em faixa própria."""
    positivos = sorted(v for v in volumes if v > 0)
    faixas = [(0, 0, 0)]
    if not positivos:
        return faixas
    limites = {}
    for nivel, percentil in enumerate((25, 50, 75, 95), 1):
        limites[positivos[ceil(len(positivos) * percentil / 100) - 1]] = nivel
    inferior = 1
    for superior, nivel in limites.items():
        faixas.append((nivel, inferior, superior))
        inferior = superior + 1
    if positivos[-1] >= inferior:
        faixas.append((5, inferior, None))
    return faixas


def intervalo_dias(inicio, fim):
    for i in range((fim - inicio).days + 1):
        yield inicio + timedelta(days=i)


def agregar_periodo(dias, inicio, fim, frequencia):
    grupos = {}
    for dia in intervalo_dias(inicio, fim):
        chave = (dia.replace(day=1) if frequencia == "Mensal"
                 else dia - timedelta(days=dia.weekday()))
        acum = grupos.setdefault(chave, Contagem())
        n = dias.get(dia)
        if n:
            acum.acumular(n)
    return grupos


def por_dia_da_semana(dias, inicio, fim):
    """Para cada dia da semana: ocorrências no calendário, dias ativos e tentativas."""
    ocorrencias = Counter()
    ativos = Counter()
    contagens = defaultdict(Contagem)
    for dia in intervalo_dias(inicio, fim):
        semana = dia.weekday()
        ocorrencias[semana] += 1
        if dia in dias:
            ativos[semana] += 1
            contagens[semana].acumular(dias[dia])
    return [(ocorrencias[i], ativos[i], contagens[i]) for i in range(7)]


class StatisticsService:
    def __init__(self, questoes: QuestionService):
        self.questoes = questoes

    def resumos_questoes(self, ids: list[int]) -> dict[int, Contagem]:
        if not ids:
            return {}
        marcas = ",".join("?" for _ in ids)
        with self.questoes.db.conectar() as c:
            return {r["questao_id"]: Contagem(r["respondidas"], r["corrigidas"], r["acertos"],
                                              r["pendentes"], r["segundos"])
                    for r in c.execute(f"""
                        SELECT t.questao_id, COUNT(*) AS respondidas,
                            SUM(CASE WHEN NOT {CORRECAO_PENDENTE} AND t.correta IS NOT NULL
                                     THEN 1 ELSE 0 END) AS corrigidas,
                            SUM(CASE WHEN NOT {CORRECAO_PENDENTE} AND t.correta=1
                                     THEN 1 ELSE 0 END) AS acertos,
                            SUM({CORRECAO_PENDENTE}) AS pendentes,
                            SUM(t.tempo_segundos) AS segundos
                        FROM tentativas t JOIN sessoes s ON s.id=t.sessao_id
                        WHERE t.questao_id IN ({marcas})
                        GROUP BY t.questao_id
                    """, ids)}

    def historico_questao(self, qid: int, limite: int, deslocamento: int = 0) -> list[dict]:
        with self.questoes.db.conectar() as c:
            linhas = [dict(r) for r in c.execute(f"""
                SELECT t.sessao_id, t.respondida_em, t.resposta, t.tempo_segundos, t.confianca,
                       CASE WHEN NOT {CORRECAO_PENDENTE} THEN t.correta END AS correta,
                       CASE WHEN NOT {CORRECAO_PENDENTE} THEN t.gabarito_na_epoca END AS gabarito,
                       {CORRECAO_PENDENTE} AS pendente, s.modo, a.ordem_alternativas
                FROM tentativas t JOIN sessoes s ON s.id=t.sessao_id
                JOIN sessao_questoes a ON a.sessao_id=t.sessao_id AND a.ordem=t.ordem
                WHERE t.questao_id=? ORDER BY t.respondida_em DESC, t.id DESC LIMIT ? OFFSET ?
            """, (qid, limite, deslocamento))]
        for r in linhas:
            mapa = json.loads(r.pop("ordem_alternativas") or "null")
            r["resposta"] = letra_exibida(r["resposta"], mapa)
            r["gabarito"] = letra_exibida(r["gabarito"], mapa)
        return linhas

    def painel(self, filtro: FiltroQuestoes, inicio: date, fim: date,
               modo: str | None = "sem_consulta") -> Painel:
        predicado, params = self.questoes.condicoes_filtro(filtro)
        params += [inicio.isoformat(), (fim + timedelta(days=1)).isoformat()]
        modo_sql = ""
        if modo is not None:
            modo_sql = " AND s.modo=?"
            params.append(modo)
        total = Contagem()
        dias = defaultdict(Contagem)
        materias = defaultdict(Contagem)
        assuntos = defaultdict(Contagem)
        dificuldades = defaultdict(Contagem)
        confiancas = defaultdict(Contagem)
        volume_por_materia = Counter()
        por_questao = {}
        unicas = set()
        sessoes = set()
        assuntos_filtro = set(filtro.assunto_ids)
        with self.questoes.db.conectar() as c:
            relacoes = defaultdict(list)
            for r in c.execute("""
                SELECT qa.questao_id, a.id AS assunto_id, a.pai_id, a.disciplina_id
                FROM questao_assuntos qa JOIN assuntos a ON a.id=qa.assunto_id
                JOIN disciplinas d ON d.id=a.disciplina_id
                ORDER BY d.ordem, d.id, a.id
            """):
                if filtro.disciplina_id is not None and r["disciplina_id"] != filtro.disciplina_id:
                    continue
                if assuntos_filtro and not ({r["assunto_id"], r["pai_id"]} & assuntos_filtro):
                    continue
                relacoes[r["questao_id"]].append((r["disciplina_id"], r["assunto_id"]))
            for r in c.execute(f"""
                SELECT t.questao_id, t.sessao_id, t.respondida_em, t.correta, t.tempo_segundos,
                       t.confianca, q.dificuldade, q.enunciado,
                       {CORRECAO_PENDENTE} AS pendente
                FROM tentativas t JOIN sessoes s ON s.id=t.sessao_id JOIN questoes q ON q.id=t.questao_id
                WHERE {predicado} AND t.respondida_em>=? AND t.respondida_em<? {modo_sql}
                ORDER BY t.respondida_em, t.id
            """, params):
                pendente = bool(r["pendente"])
                correta = None if pendente else r["correta"]
                segundos = r["tempo_segundos"]
                total.registrar(correta, pendente, segundos)
                dias[date.fromisoformat(r["respondida_em"][:10])].registrar(correta, pendente, segundos)
                unicas.add(r["questao_id"])
                sessoes.add(r["sessao_id"])
                dificuldades[r["dificuldade"]].registrar(correta, pendente, segundos)
                confiancas[r["confianca"] or "nao_informada"].registrar(correta, pendente, segundos)
                qid = r["questao_id"]
                if qid not in por_questao:
                    por_questao[qid] = QuestaoRespondida(r["enunciado"])
                por_questao[qid].registrar(None if correta is None else bool(correta))
                vinculos = relacoes[r["questao_id"]]
                volume_por_materia[vinculos[0][0] if vinculos else None] += 1
                for did in {did for did, _ in vinculos}:
                    materias[did].registrar(correta, pendente, segundos)
                for aid in {aid for _, aid in vinculos}:
                    assuntos[aid].registrar(correta, pendente, segundos)
        maior = atual = 0
        for dia in intervalo_dias(inicio, fim):
            atual = atual + 1 if dia in dias else 0
            maior = max(maior, atual)
        return Painel(total, dict(dias), dict(materias), dict(assuntos), maior, total.segundos / 60,
                      len(unicas), len(sessoes), dict(dificuldades), dict(confiancas),
                      dict(volume_por_materia), por_questao)
