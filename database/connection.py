"""Acesso ao SQLite.

Cada operação abre sua própria conexão curta (barato no SQLite e seguro com
as threads do Streamlit). Chaves estrangeiras SEMPRE ativas: é isso que impede
apagar algo que ainda tem histórico ligado.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class Database:
    def __init__(self, caminho: str | Path):
        self.caminho = Path(caminho)

    @contextmanager
    def conectar(self) -> Iterator[sqlite3.Connection]:
        """Abre conexão; faz commit ao sair, ou rollback se houver erro."""
        conn = sqlite3.connect(self.caminho, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()
