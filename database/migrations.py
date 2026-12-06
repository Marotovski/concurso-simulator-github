"""Migrações do esquema.

Como funciona:
- Cada arquivo database/migrations/NNN_descricao.sql é uma migração.
  Quando a mudança exige lógica (ex.: recalcular dados), pode ser NNN_descricao.py
  com uma função `aplicar(conn)`. Migrações .py não devem importar o código do
  programa (que evolui); copie para dentro delas o que precisarem.
- A versão aplicada fica no próprio banco (PRAGMA user_version).
- Cada migração roda numa transação: ou aplica por inteiro, ou nada muda.
- Antes de migrar um banco que já tem dados, é feita uma cópia de segurança.
- Migrações já publicadas NUNCA são editadas; mudanças novas = arquivo novo.
"""
from __future__ import annotations

import importlib.util
import re
import sqlite3
from datetime import datetime
from pathlib import Path

DIR_MIGRACOES = Path(__file__).parent / "migrations"
_PADRAO = re.compile(r"^(\d{3})_.+\.(sql|py)$")


class ErroMigracao(RuntimeError):
    pass


def listar_migracoes(diretorio: Path = DIR_MIGRACOES) -> list[tuple[int, Path]]:
    achadas = []
    for arq in sorted(diretorio.iterdir()):
        m = _PADRAO.match(arq.name)
        if m:
            achadas.append((int(m.group(1)), arq))
    versoes = [v for v, _ in achadas]
    if versoes != list(range(1, len(versoes) + 1)):
        raise ErroMigracao(f"Numeração de migrações inconsistente: {versoes}")
    return achadas


def versao_atual(caminho_banco: Path) -> int:
    conn = sqlite3.connect(caminho_banco)
    try:
        return conn.execute("PRAGMA user_version").fetchone()[0]
    finally:
        conn.close()


def _copia_seguranca(caminho_banco: Path, pasta_backups: Path, versao: int) -> Path:
    pasta_backups.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
    destino = pasta_backups / f"pre_migracao_v{versao}_{carimbo}.db"
    origem = sqlite3.connect(caminho_banco)
    copia = sqlite3.connect(destino)
    try:
        origem.backup(copia)  # API oficial: cópia consistente
    finally:
        copia.close()
        origem.close()
    return destino


def _aplicar_python(conn: sqlite3.Connection, arquivo: Path, versao: int) -> None:
    spec = importlib.util.spec_from_file_location(f"migracao_{versao:03d}", arquivo)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    conn.execute("BEGIN")
    modulo.aplicar(conn)  # deve usar apenas conn.execute (nada de executescript/commit)
    conn.execute(f"PRAGMA user_version = {versao}")
    conn.execute("COMMIT")


def migrar(
    caminho_banco: Path,
    pasta_backups: Path | None = None,
    diretorio_migracoes: Path = DIR_MIGRACOES,
) -> list[int]:
    """Aplica as migrações pendentes. Retorna as versões aplicadas."""
    caminho_banco = Path(caminho_banco)
    migracoes = listar_migracoes(diretorio_migracoes)
    ultima = migracoes[-1][0] if migracoes else 0
    existia = caminho_banco.exists() and caminho_banco.stat().st_size > 0
    atual = versao_atual(caminho_banco) if existia else 0

    if atual > ultima:
        raise ErroMigracao(
            f"O banco está na versão {atual}, mais nova que este programa ({ultima}). "
            "Atualize o programa; não use um banco mais novo com código antigo."
        )
    pendentes = [(v, a) for v, a in migracoes if v > atual]
    if not pendentes:
        return []

    if existia and atual > 0 and pasta_backups is not None:
        _copia_seguranca(caminho_banco, pasta_backups, atual)

    conn = sqlite3.connect(caminho_banco)
    conn.execute("PRAGMA foreign_keys = ON")
    aplicadas = []
    try:
        for versao, arquivo in pendentes:
            try:
                if arquivo.suffix == ".sql":
                    sql = arquivo.read_text(encoding="utf-8")
                    conn.executescript(
                        f"BEGIN;\n{sql}\nPRAGMA user_version = {versao};\nCOMMIT;")
                else:
                    _aplicar_python(conn, arquivo, versao)
            except Exception as exc:
                if conn.in_transaction:
                    conn.rollback()
                raise ErroMigracao(f"Falha na migração {arquivo.name}: {exc}") from exc
            aplicadas.append(versao)
    finally:
        conn.close()
    return aplicadas
