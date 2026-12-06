from __future__ import annotations

from dataclasses import dataclass, field

TIPOS = {
    "multipla_escolha": "Múltipla escolha",
    "verdadeiro_falso": "Verdadeiro/Falso",
    "discursiva": "Discursiva",
}
DIFICULDADES = {"facil": "Fácil", "medio": "Médio", "dificil": "Difícil"}


def letras(n: int) -> list[str]:
    return [chr(ord("A") + i) for i in range(n)]


@dataclass
class Anexo:
    id: int
    nome_original: str
    caminho: str  # relativo à pasta de dados


@dataclass
class Questao:
    """Questão completa. Serve de entrada (cadastro/edição) e de saída (consulta).

    `alternativas` guarda só os textos, em ordem; as letras (A, B, C...) são
    derivadas da posição.
    """
    tipo: str = "multipla_escolha"
    enunciado: str = ""
    gabarito: str | None = None
    alternativas: list[str] = field(default_factory=list)
    assunto_ids: list[int] = field(default_factory=list)
    comentario: str | None = None
    referencia: str | None = None
    url_origem: str | None = None
    dificuldade: str = "medio"
    banca: str | None = None  # nome; criada automaticamente se ainda não existir
    concurso: str | None = None
    ano: int | None = None
    cargo: str | None = None
    observacoes: str | None = None
    tags: list[str] = field(default_factory=list)
    # preenchidos na leitura:
    id: int | None = None
    arquivada: bool = False
    mesclada_em_id: int | None = None  # se preenchido: foi mesclada nessa questão
    criado_em: str | None = None
    atualizado_em: str | None = None
    anexos: list[Anexo] = field(default_factory=list)


@dataclass
class FiltroQuestoes:
    texto: str = ""
    disciplina_id: int | None = None
    assunto_ids: list[int] = field(default_factory=list)  # inclui subassuntos
    banca_id: int | None = None
    dificuldade: str | None = None
    tipo: str | None = None
    tag: str | None = None
    ano: int | None = None
    arquivadas: bool | None = False  # False = ativas; True = arquivadas; None = ambas
    questao_id: int | None = None


@dataclass
class Similar:
    id: int
    similaridade: float  # 0.0 a 1.0
    arquivada: bool = False
