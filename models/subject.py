from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Assunto:
    id: int
    disciplina_id: int
    pai_id: int | None
    nome: str
    ordem: int = 0
    peso: int = 3
    total_questoes: int = 0
    filhos: list["Assunto"] = field(default_factory=list)


@dataclass
class Disciplina:
    id: int
    nome: str
    ordem: int = 0
    peso: int = 3
    total_questoes: int = 0
    assuntos: list[Assunto] = field(default_factory=list)
