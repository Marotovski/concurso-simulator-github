"""Exceções de negócio (a interface apenas as exibe)."""
from __future__ import annotations


class ErroNegocio(Exception):
    """Operação recusada por uma regra do sistema."""


class ErroValidacao(ErroNegocio):
    def __init__(self, erros: list[str]):
        self.erros = erros
        super().__init__("; ".join(erros))
