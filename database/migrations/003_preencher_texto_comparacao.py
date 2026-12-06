"""Migração 003 — preenche texto_comparacao das questões já cadastradas.

A função de normalização é copiada de propósito: migrações são "congeladas" e não
podem mudar de comportamento se o código do programa evoluir.
"""
import re
import unicodedata


def _normalizar(texto):
    if not texto:
        return ""
    t = unicodedata.normalize("NFKD", texto)
    t = "".join(ch for ch in t if not unicodedata.combining(ch)).lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def aplicar(conn):
    for questao_id, enunciado in conn.execute("SELECT id, enunciado FROM questoes").fetchall():
        alternativas = [r[0] for r in conn.execute(
            "SELECT texto FROM alternativas WHERE questao_id = ? ORDER BY letra", (questao_id,))]
        conn.execute("UPDATE questoes SET texto_comparacao = ? WHERE id = ?",
                     (_normalizar(" ".join([enunciado, *alternativas])), questao_id))
