"""Sessões de resolução e correção, independentes da interface."""
from __future__ import annotations

import json
import random

from database.connection import Database
from models.question import letras
from services.erros import ErroNegocio
from services.question_service import QuestionService

MODOS = {"com_consulta": "Com consulta", "sem_consulta": "Sem consulta"}
CONFIANCAS = {"baixa": "Baixa", "media": "Média", "alta": "Alta"}
CORRECAO_PENDENTE = "(s.modo='sem_consulta' AND s.finalizada_em IS NULL)"


def letra_exibida(valor, mapa):
    return letras(len(mapa))[mapa.index(valor)] if mapa and valor in mapa else valor


def _selecionar_equilibrado(c, disciplinas: list[int], quantidade: int) -> list[tuple[int, str]]:
    sql = """
        SELECT DISTINCT q.id, d.id AS disciplina_id, d.nome, d.ordem
        FROM questoes q JOIN questao_assuntos qa ON qa.questao_id=q.id
        JOIN assuntos a ON a.id=qa.assunto_id JOIN disciplinas d ON d.id=a.disciplina_id
        WHERE q.arquivada=0
    """
    if disciplinas:
        marcas = ",".join("?" for _ in disciplinas)
        sql += f" AND d.id IN ({marcas})"
    grupos: dict[int, list[int]] = {}
    nomes: dict[int, str] = {}
    vistas = set()
    for r in c.execute(sql + " ORDER BY d.ordem, d.id, q.id", disciplinas):
        if r["id"] not in vistas:
            vistas.add(r["id"])
            grupos.setdefault(r["disciplina_id"], []).append(r["id"])
            nomes[r["disciplina_id"]] = r["nome"]
    if len(vistas) < quantidade:
        raise ErroNegocio(f"Há apenas {len(vistas)} questões disponíveis com esse filtro.")
    for grupo in grupos.values():
        random.shuffle(grupo)
    escolhidas: list[tuple[int, str]] = []
    while len(escolhidas) < quantidade:
        rodada = list(grupos)
        random.shuffle(rodada)
        for did in rodada:
            grupo = grupos[did]
            escolhidas.append((grupo.pop(), nomes[did]))
            if not grupo:
                del grupos[did]
            if len(escolhidas) == quantidade:
                break
    return escolhidas


class SolveService:
    def __init__(self, db: Database, questoes: QuestionService):
        self.db = db
        self.questoes = questoes

    def iniciar(self, modo: str, disciplinas: list[int], quantidade: int,
                embaralhar: bool = False) -> int:
        if modo not in MODOS or quantidade < 1:
            raise ErroNegocio("Informe um modo e uma quantidade válida.")
        filtros = json.dumps({"disciplinas": disciplinas, "quantidade": quantidade,
                              "embaralhar": embaralhar})
        with self.db.conectar() as c:
            c.execute("BEGIN IMMEDIATE")
            escolhidas = _selecionar_equilibrado(c, disciplinas, quantidade)
            if embaralhar:
                random.shuffle(escolhidas)
            else:
                escolhidas.sort()
            sid = c.execute("INSERT INTO sessoes(modo, filtros_json) VALUES (?, ?)",
                            (modo, filtros)).lastrowid
            for ordem, (qid, disciplina) in enumerate(escolhidas, 1):
                mapa = None
                if embaralhar:
                    q = self.questoes._carregar(c, qid)
                    if q.tipo == "multipla_escolha":
                        mapa = letras(len(q.alternativas))
                        random.shuffle(mapa)
                c.execute("""INSERT INTO sessao_questoes
                          (sessao_id, ordem, questao_id, ordem_alternativas, disciplina)
                          VALUES (?, ?, ?, ?, ?)""",
                          (sid, ordem, qid, json.dumps(mapa) if mapa else None, disciplina))
            return sid

    def observacoes_da_questao(self, questao_id: int) -> list[dict]:
        with self.db.conectar() as c:
            return [dict(r) for r in c.execute("""
                SELECT observacao, respondida_em, sessao_id FROM tentativas
                WHERE questao_id=? AND observacao IS NOT NULL
                ORDER BY respondida_em DESC, id DESC
            """, (questao_id,))]

    def listar(self) -> list[dict]:
        with self.db.conectar() as c:
            return [dict(r) for r in c.execute("""
                SELECT s.*, (SELECT COUNT(*) FROM sessao_questoes f WHERE f.sessao_id=s.id) total,
                       (SELECT COUNT(*) FROM tentativas t WHERE t.sessao_id=s.id) respondidas
                FROM sessoes s ORDER BY s.id DESC
            """)]

    @staticmethod
    def _proxima(c, sid):
        return c.execute("""
            SELECT f.* FROM sessao_questoes f JOIN sessoes s ON s.id=f.sessao_id
            WHERE s.id=? AND s.finalizada_em IS NULL AND NOT EXISTS (
                SELECT 1 FROM tentativas t WHERE t.sessao_id=f.sessao_id AND t.ordem=f.ordem)
            ORDER BY f.ordem LIMIT 1
        """, (sid,)).fetchone()

    def proxima(self, sid: int):
        with self.db.conectar() as c:
            item = self._proxima(c, sid)
            if item:
                q = self.questoes._carregar(c, item["questao_id"])
                mapa = self._mapa(item, q)
                if mapa:
                    q.alternativas = self._ordenar_alternativas(q.alternativas, mapa)
                return item["ordem"], q, self._disciplina(c, item["questao_id"], item["disciplina"])
        return None

    @staticmethod
    def _disciplina(c, qid, nome):
        if nome:
            return nome
        r = c.execute("""
            SELECT d.nome FROM questao_assuntos qa JOIN assuntos a ON a.id=qa.assunto_id
            JOIN disciplinas d ON d.id=a.disciplina_id
            WHERE qa.questao_id=? ORDER BY d.ordem, d.id LIMIT 1
        """, (qid,)).fetchone()
        return r["nome"] if r else None

    @staticmethod
    def _ordenar_alternativas(alternativas, mapa):
        if mapa and len(mapa) == len(alternativas):
            return [alternativas[ord(letra) - ord("A")] for letra in mapa]
        return alternativas

    @staticmethod
    def _mapa(item, q):
        if item["ordem_alternativas"] and q.tipo == "multipla_escolha":
            mapa = json.loads(item["ordem_alternativas"])
            if len(mapa) == len(q.alternativas):
                return mapa
        return None

    def responder(self, sid: int, ordem: int, resposta: str, tempo_segundos: int,
                  confianca: str | None = None, observacao: str = "") -> None:
        with self.db.conectar() as c:
            c.execute("BEGIN IMMEDIATE")
            item = self._proxima(c, sid)
            if not item or item["ordem"] != ordem:
                raise ErroNegocio("Esta questão já foi respondida ou a sessão foi encerrada.")
            q = self.questoes._carregar(c, item["questao_id"])
            resposta = resposta.strip()
            mapa = self._mapa(item, q)
            if q.tipo != "discursiva":
                resposta = resposta.upper()
                opcoes = letras(len(q.alternativas)) if q.tipo == "multipla_escolha" else ("V", "F")
                if resposta not in opcoes:
                    raise ErroNegocio("Selecione uma resposta.")
                if mapa:
                    resposta = mapa[ord(resposta) - ord("A")]
            elif not resposta:
                raise ErroNegocio("Escreva sua resposta.")
            if not mapa and item["ordem_alternativas"]:
                c.execute("""UPDATE sessao_questoes SET ordem_alternativas=NULL
                             WHERE sessao_id=? AND ordem=?""", (sid, ordem))
            if confianca is not None and confianca not in CONFIANCAS:
                raise ErroNegocio("Confiança inválida.")
            correta = None if q.tipo == "discursiva" else int(resposta == q.gabarito)
            destino = q
            while destino.mesclada_em_id:
                destino = self.questoes._carregar(c, destino.mesclada_em_id)
            c.execute("""
                INSERT INTO tentativas(questao_id, sessao_id, ordem, resposta, correta,
                    gabarito_na_epoca, comentario_na_epoca, tempo_segundos, confianca, observacao,
                    enunciado_na_epoca, alternativas_na_epoca)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (destino.id, sid, ordem, resposta, correta, q.gabarito, q.comentario,
                  max(0, tempo_segundos), confianca, observacao.strip() or None, q.enunciado,
                  json.dumps(self._ordenar_alternativas(q.alternativas, mapa), ensure_ascii=False)))

    def finalizar(self, sid: int) -> None:
        with self.db.conectar() as c:
            c.execute("BEGIN IMMEDIATE")
            if self._proxima(c, sid):
                raise ErroNegocio("Responda todas as questões antes de encerrar.")
            c.execute("""UPDATE sessoes SET finalizada_em=strftime('%Y-%m-%dT%H:%M:%S','now','localtime')
                         WHERE id=? AND finalizada_em IS NULL""", (sid,))

    def resultados(self, sid: int) -> list[dict]:
        with self.db.conectar() as c:
            resultados = [dict(r) for r in c.execute("""
                SELECT t.*, COALESCE(t.enunciado_na_epoca,q.enunciado) AS enunciado,
                       a.questao_id AS questao_original, a.ordem_alternativas, a.disciplina, q.tipo
                FROM tentativas t JOIN sessoes s ON s.id=t.sessao_id
                JOIN sessao_questoes a ON a.sessao_id=t.sessao_id AND a.ordem=t.ordem
                JOIN questoes q ON q.id=a.questao_id
                WHERE s.id=? AND (s.modo='com_consulta' OR s.finalizada_em IS NOT NULL)
                ORDER BY t.ordem
            """, (sid,))]
            for t in resultados:
                qid = t["questao_original"]
                t["disciplina"] = self._disciplina(c, qid, t["disciplina"])
                mapa = json.loads(t.pop("ordem_alternativas") or "null")
                if t["alternativas_na_epoca"] is not None:
                    t["alternativas"] = json.loads(t["alternativas_na_epoca"])
                else:
                    alts = [r[0] for r in c.execute(
                        "SELECT texto FROM alternativas WHERE questao_id=? ORDER BY letra", (qid,)
                    )]
                    t["alternativas"] = self._ordenar_alternativas(alts, mapa)
                for campo in ("resposta", "gabarito_na_epoca"):
                    valor = t[campo]
                    t[campo + "_exibida"] = letra_exibida(valor, mapa)
        return resultados
