"""Configuração de locais de armazenamento.

O padrão é <pasta do usuário>/BancoQuestoes. A distribuição portátil
inclui o arquivo modo-portatil.txt e usa a pasta BancoQuestoes ao lado do programa.
Para usar outro local, defina a variável de ambiente BANCO_QUESTOES_DIR.
"""
from __future__ import annotations

import os
from pathlib import Path

NOME_ARQUIVO_BANCO = "banco.db"
PASTA_PROGRAMA = Path(__file__).resolve().parent


def diretorio_dados() -> Path:
    """Pasta onde ficam todos os dados do usuário."""
    valor = os.environ.get("BANCO_QUESTOES_DIR")
    if valor:
        return Path(valor).expanduser().resolve()
    portatil = (PASTA_PROGRAMA / "modo-portatil.txt").is_file()
    base = (PASTA_PROGRAMA if portatil else Path.home()) / "BancoQuestoes"
    return base.resolve()


def caminho_banco(base: Path | None = None) -> Path:
    return (base or diretorio_dados()) / NOME_ARQUIVO_BANCO


def diretorio_anexos(base: Path | None = None) -> Path:
    return (base or diretorio_dados()) / "anexos"


def diretorio_backups(base: Path | None = None) -> Path:
    return (base or diretorio_dados()) / "backups"


def garantir_diretorios(base: Path | None = None) -> Path:
    base = base or diretorio_dados()
    for pasta in (base, diretorio_anexos(base), diretorio_backups(base)):
        pasta.mkdir(parents=True, exist_ok=True)
    return base
