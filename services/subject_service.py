"""Disciplinas → Assuntos → Subassuntos.

Regras principais:
- No máximo 2 níveis abaixo da disciplina (assunto e subassunto).
- Nunca se apaga assunto/disciplina que ainda tenha questões ou filhos;
  para "apagar" um assunto com questões, use `mesclar_assunto`, que move
  as questões para outro assunto antes.
- Mover assuntos não altera as questões: elas apontam para o assunto,
  e a disciplina é derivada dele.
"""
from __future__ import annotations

import sqlite3

from database.connection import Database
from models.subject import Assunto, Disciplina
from services.erros import ErroNegocio


def _nome_valido(nome: str, rotulo: str) -> str:
    nome = " ".join((nome or "").split())
    if not nome:
        raise ErroNegocio(f"O nome do(a) {rotulo} não pode ficar vazio.")
    return nome


def _peso_valido(peso: int) -> int:
    if not 1 <= int(peso) <= 5:
        raise ErroNegocio("O peso deve estar entre 1 e 5.")
    return int(peso)


class SubjectService:
    def __init__(self, db: Database):
        self.db = db

    # ------------------------------------------------------------ consulta
    def arvore(self) -> list[Disciplina]:
        """Estrutura completa, com contagem de questões ativas."""
        with self.db.conectar() as c:
            disc_rows = c.execute(
                "SELECT id, nome, ordem, peso FROM disciplinas ORDER BY ordem, nome"
            ).fetchall()
            ass_rows = c.execute(
                """SELECT a.id, a.disciplina_id, a.pai_id, a.nome, a.ordem, a.peso,
                          (SELECT COUNT(*) FROM questao_assuntos qa
                             JOIN questoes q ON q.id = qa.questao_id
                            WHERE qa.assunto_id = a.id AND q.arquivada = 0) AS total
                   FROM assuntos a ORDER BY a.ordem, a.nome"""
            ).fetchall()
            disc_totais = {
                r["disciplina_id"]: r["total"]
                for r in c.execute(
                    """SELECT a.disciplina_id, COUNT(DISTINCT qa.questao_id) AS total
                         FROM questao_assuntos qa
                         JOIN assuntos a ON a.id = qa.assunto_id
                         JOIN questoes q ON q.id = qa.questao_id
                        WHERE q.arquivada = 0 GROUP BY a.disciplina_id"""
                )
            }
        por_id = {
            r["id"]: Assunto(r["id"], r["disciplina_id"], r["pai_id"], r["nome"],
                             r["ordem"], r["peso"], r["total"])
            for r in ass_rows
        }
        disciplinas = {
            r["id"]: Disciplina(r["id"], r["nome"], r["ordem"], r["peso"],
                                disc_totais.get(r["id"], 0))
            for r in disc_rows
        }
        for a in por_id.values():
            if a.pai_id is None:
                disciplinas[a.disciplina_id].assuntos.append(a)
            else:
                por_id[a.pai_id].filhos.append(a)
        return list(disciplinas.values())

    def rotulos_assuntos(self) -> dict[int, str]:
        """{assunto_id: 'Disciplina › Assunto › Subassunto'} para seletores."""
        rotulos: dict[int, str] = {}
        for d in self.arvore():
            for a in d.assuntos:
                rotulos[a.id] = f"{d.nome} › {a.nome}"
                for f in a.filhos:
                    rotulos[f.id] = f"{d.nome} › {a.nome} › {f.nome}"
        return rotulos

    def obter_assunto(self, assunto_id: int) -> Assunto:
        with self.db.conectar() as c:
            r = c.execute("SELECT * FROM assuntos WHERE id = ?", (assunto_id,)).fetchone()
        if not r:
            raise ErroNegocio("Assunto não encontrado.")
        return Assunto(r["id"], r["disciplina_id"], r["pai_id"], r["nome"], r["ordem"], r["peso"])

    # --------------------------------------------------------- disciplinas
    def criar_disciplina(self, nome: str, peso: int = 3) -> int:
        nome = _nome_valido(nome, "disciplina")
        peso = _peso_valido(peso)
        with self.db.conectar() as c:
            ordem = c.execute("SELECT COALESCE(MAX(ordem), 0) + 1 FROM disciplinas").fetchone()[0]
            try:
                cur = c.execute(
                    "INSERT INTO disciplinas (nome, ordem, peso) VALUES (?, ?, ?)",
                    (nome, ordem, peso),
                )
            except sqlite3.IntegrityError:
                raise ErroNegocio(f"Já existe a disciplina “{nome}”.")
            return cur.lastrowid

    def editar_disciplina(self, disciplina_id: int, nome: str, peso: int) -> None:
        nome = _nome_valido(nome, "disciplina")
        peso = _peso_valido(peso)
        with self.db.conectar() as c:
            try:
                cur = c.execute(
                    "UPDATE disciplinas SET nome = ?, peso = ? WHERE id = ?",
                    (nome, peso, disciplina_id),
                )
            except sqlite3.IntegrityError:
                raise ErroNegocio(f"Já existe a disciplina “{nome}”.")
            if cur.rowcount == 0:
                raise ErroNegocio("Disciplina não encontrada.")

    def excluir_disciplina(self, disciplina_id: int) -> None:
        with self.db.conectar() as c:
            n = c.execute(
                "SELECT COUNT(*) FROM assuntos WHERE disciplina_id = ?", (disciplina_id,)
            ).fetchone()[0]
            if n:
                raise ErroNegocio(
                    "Esta disciplina ainda tem assuntos. Mova ou mescle os assuntos "
                    "antes de excluí-la."
                )
            c.execute("DELETE FROM disciplinas WHERE id = ?", (disciplina_id,))

    # ------------------------------------------------------------ assuntos
    def criar_assunto(self, disciplina_id: int, nome: str, pai_id: int | None = None,
                      peso: int = 3) -> int:
        nome = _nome_valido(nome, "assunto")
        peso = _peso_valido(peso)
        with self.db.conectar() as c:
            if not c.execute("SELECT 1 FROM disciplinas WHERE id = ?", (disciplina_id,)).fetchone():
                raise ErroNegocio("Disciplina não encontrada.")
            if pai_id is not None:
                pai = c.execute("SELECT disciplina_id, pai_id FROM assuntos WHERE id = ?",
                                (pai_id,)).fetchone()
                if not pai or pai["disciplina_id"] != disciplina_id:
                    raise ErroNegocio("O assunto-pai não pertence a esta disciplina.")
                if pai["pai_id"] is not None:
                    raise ErroNegocio("Só há dois níveis: assunto e subassunto.")
            ordem = c.execute(
                "SELECT COALESCE(MAX(ordem), 0) + 1 FROM assuntos "
                "WHERE disciplina_id = ? AND COALESCE(pai_id, 0) = COALESCE(?, 0)",
                (disciplina_id, pai_id),
            ).fetchone()[0]
            try:
                cur = c.execute(
                    "INSERT INTO assuntos (disciplina_id, pai_id, nome, ordem, peso) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (disciplina_id, pai_id, nome, ordem, peso),
                )
            except sqlite3.IntegrityError:
                raise ErroNegocio(f"Já existe “{nome}” neste nível.")
            return cur.lastrowid

    def editar_assunto(self, assunto_id: int, nome: str, peso: int) -> None:
        nome = _nome_valido(nome, "assunto")
        peso = _peso_valido(peso)
        with self.db.conectar() as c:
            try:
                cur = c.execute("UPDATE assuntos SET nome = ?, peso = ? WHERE id = ?",
                                (nome, peso, assunto_id))
            except sqlite3.IntegrityError:
                raise ErroNegocio(f"Já existe “{nome}” neste nível.")
            if cur.rowcount == 0:
                raise ErroNegocio("Assunto não encontrado.")

    def mover_assunto(self, assunto_id: int, nova_disciplina_id: int,
                      novo_pai_id: int | None = None) -> None:
        """Move um assunto (com seus subassuntos) para outra disciplina e/ou pai.
        As questões continuam ligadas ao assunto — nada é perdido."""
        with self.db.conectar() as c:
            a = c.execute("SELECT * FROM assuntos WHERE id = ?", (assunto_id,)).fetchone()
            if not a:
                raise ErroNegocio("Assunto não encontrado.")
            if not c.execute("SELECT 1 FROM disciplinas WHERE id = ?",
                             (nova_disciplina_id,)).fetchone():
                raise ErroNegocio("Disciplina de destino não encontrada.")
            tem_filhos = c.execute("SELECT 1 FROM assuntos WHERE pai_id = ?",
                                   (assunto_id,)).fetchone()
            if novo_pai_id is not None:
                if novo_pai_id == assunto_id:
                    raise ErroNegocio("Um assunto não pode ser pai de si mesmo.")
                pai = c.execute("SELECT disciplina_id, pai_id FROM assuntos WHERE id = ?",
                                (novo_pai_id,)).fetchone()
                if not pai or pai["disciplina_id"] != nova_disciplina_id:
                    raise ErroNegocio("O assunto-pai precisa estar na disciplina de destino.")
                if pai["pai_id"] is not None:
                    raise ErroNegocio("Só há dois níveis: assunto e subassunto.")
                if tem_filhos:
                    raise ErroNegocio("Este assunto tem subassuntos; ele só pode virar "
                                      "subassunto depois de mover ou mesclar os seus.")
            try:
                c.execute("UPDATE assuntos SET disciplina_id = ?, pai_id = ? WHERE id = ?",
                          (nova_disciplina_id, novo_pai_id, assunto_id))
                c.execute("UPDATE assuntos SET disciplina_id = ? WHERE pai_id = ?",
                          (nova_disciplina_id, assunto_id))
            except sqlite3.IntegrityError:
                raise ErroNegocio("Já existe um assunto com esse nome no destino.")

    def excluir_assunto(self, assunto_id: int) -> None:
        with self.db.conectar() as c:
            if c.execute("SELECT 1 FROM assuntos WHERE pai_id = ?", (assunto_id,)).fetchone():
                raise ErroNegocio("Este assunto tem subassuntos. Mova-os ou mescle-os antes.")
            if c.execute("SELECT 1 FROM questao_assuntos WHERE assunto_id = ?",
                         (assunto_id,)).fetchone():
                raise ErroNegocio(
                    "Existem questões (inclusive arquivadas) neste assunto. Use “Mesclar” "
                    "para movê-las a outro assunto e então excluir."
                )
            c.execute("DELETE FROM assuntos WHERE id = ?", (assunto_id,))

    def mesclar_assunto(self, origem_id: int, destino_id: int) -> None:
        """Move todas as questões de `origem` para `destino` e exclui `origem`."""
        if origem_id == destino_id:
            raise ErroNegocio("Origem e destino são o mesmo assunto.")
        with self.db.conectar() as c:
            if c.execute("SELECT 1 FROM assuntos WHERE pai_id = ?", (origem_id,)).fetchone():
                raise ErroNegocio("O assunto de origem tem subassuntos. Mova-os antes.")
            for aid in (origem_id, destino_id):
                if not c.execute("SELECT 1 FROM assuntos WHERE id = ?", (aid,)).fetchone():
                    raise ErroNegocio("Assunto não encontrado.")
            c.execute(
                "INSERT OR IGNORE INTO questao_assuntos (questao_id, assunto_id) "
                "SELECT questao_id, ? FROM questao_assuntos WHERE assunto_id = ?",
                (destino_id, origem_id),
            )
            c.execute("DELETE FROM questao_assuntos WHERE assunto_id = ?", (origem_id,))
            c.execute("DELETE FROM assuntos WHERE id = ?", (origem_id,))
