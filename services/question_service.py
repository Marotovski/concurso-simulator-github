"""Cadastro, edição e consulta de questões.

Decisões de preservação de dados:
- Questões NÃO são apagadas: são arquivadas (reversível). Quando existir
  histórico de tentativas (Etapa 2), a exclusão definitiva só será permitida
  para questões sem nenhuma tentativa.
- Editar uma questão nunca mexe em tentativas: elas apontam para o ID da
  questão, que não muda.
- Questões parecidas são apenas AVISADAS (nunca bloqueiam): a semelhança é medida
  sobre enunciado + alternativas. O usuário decide salvar mesmo assim ou mesclar.
- Mesclar não apaga: a questão absorvida fica arquivada, apontando para a que ficou.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
import uuid
from datetime import date
from pathlib import Path

from database.connection import Database
from models.question import (DIFICULDADES, TIPOS, Anexo, FiltroQuestoes, Questao, Similar,
                             letras)
from services.erros import ErroNegocio, ErroValidacao

EXTENSOES_ANEXO = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf"}
TAMANHO_MAX_ANEXO = 20 * 1024 * 1024  # 20 MB
LIMIAR_SIMILARIDADE = 0.70  # acima disso, avisa "muito parecida"


def normalizar(texto: str | None) -> str:
    """Minúsculas, sem acentos, só letras/números separados por 1 espaço."""
    if not texto:
        return ""
    t = unicodedata.normalize("NFKD", texto)
    t = "".join(ch for ch in t if not unicodedata.combining(ch)).lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def _opcional(valor: str | None) -> str | None:
    valor = (valor or "").strip()
    return valor or None


class QuestionService:
    def __init__(self, db: Database, dados_dir: Path):
        self.db = db
        self.dados_dir = Path(dados_dir)
        self.anexos_dir = self.dados_dir / "anexos"

    # ----------------------------------------------------------- validação
    def _preparar(self, q: Questao) -> Questao:
        """Limpa os campos (espaços etc.) e valida. Retorna uma cópia limpa."""
        erros: list[str] = []
        enunciado = (q.enunciado or "").strip()
        if not enunciado:
            erros.append("Informe o enunciado.")
        if q.tipo not in TIPOS:
            erros.append("Tipo de questão inválido.")
        if q.dificuldade not in DIFICULDADES:
            erros.append("Dificuldade inválida.")

        alternativas = [(a or "").strip() for a in q.alternativas]
        while alternativas and not alternativas[-1]:
            alternativas.pop()
        gabarito = _opcional(q.gabarito)

        if q.tipo == "multipla_escolha":
            if len(alternativas) < 2:
                erros.append("Questões de múltipla escolha precisam de pelo menos 2 alternativas.")
            elif any(not a for a in alternativas):
                erros.append("Há alternativa vazia entre alternativas preenchidas.")
            if not gabarito and not q.arquivada:
                erros.append("Informe o gabarito.")
            elif gabarito and gabarito.upper() not in letras(len(alternativas)):
                erros.append("O gabarito deve ser uma das letras das alternativas.")
            elif gabarito:
                gabarito = gabarito.upper()
        elif q.tipo == "verdadeiro_falso":
            alternativas = []
            if (gabarito or "").upper() not in ("V", "F"):
                erros.append("O gabarito de verdadeiro/falso deve ser V ou F.")
            else:
                gabarito = gabarito.upper()
        elif q.tipo == "discursiva":
            alternativas = []  # gabarito = resposta-modelo, opcional

        assunto_ids = list(dict.fromkeys(q.assunto_ids))
        if not assunto_ids:
            erros.append("Escolha pelo menos um assunto.")

        ano = q.ano
        if ano is not None and not 1900 <= int(ano) <= date.today().year + 1:
            erros.append("Ano da prova inválido.")
        url = _opcional(q.url_origem)
        if url and not url.lower().startswith(("http://", "https://")):
            erros.append("A URL de origem deve começar com http:// ou https://.")

        tags = []
        vistas = set()
        for t in q.tags:
            t = " ".join((t or "").split())
            if t and t.casefold() not in vistas:
                vistas.add(t.casefold())
                tags.append(t)

        if erros:
            raise ErroValidacao(erros)
        return Questao(
            tipo=q.tipo, enunciado=enunciado, gabarito=gabarito, alternativas=alternativas,
            assunto_ids=assunto_ids, comentario=_opcional(q.comentario),
            referencia=_opcional(q.referencia), url_origem=url,
            dificuldade=q.dificuldade, banca=_opcional(q.banca),
            concurso=_opcional(q.concurso), ano=int(ano) if ano else None,
            cargo=_opcional(q.cargo), observacoes=_opcional(q.observacoes),
            tags=tags, id=q.id, arquivada=q.arquivada,
        )

    def validar(self, q: Questao) -> None:
        """Levanta ErroValidacao se a questão estiver incompleta/inválida."""
        self._preparar(q)

    @staticmethod
    def _texto_comparacao(q: Questao) -> str:
        return normalizar(" ".join([q.enunciado, *q.alternativas]))

    @staticmethod
    def _hash(enunciado: str) -> str:
        return hashlib.sha256(normalizar(enunciado).encode("utf-8")).hexdigest()

    @staticmethod
    def _texto_busca(q: Questao) -> str:
        partes = [q.enunciado, *q.alternativas, q.comentario, q.concurso, q.cargo,
                  q.referencia, q.observacoes, " ".join(q.tags)]
        return normalizar(" ".join(p for p in partes if p))

    # -------------------------------------------------------------- gravação
    def _resolver_banca(self, c, nome: str | None) -> int | None:
        if not nome:
            return None
        r = c.execute("SELECT id FROM bancas WHERE nome = ? COLLATE NOCASE", (nome,)).fetchone()
        if r:
            return r["id"]
        return c.execute("INSERT INTO bancas (nome) VALUES (?)", (nome,)).lastrowid

    def _gravar_relacionamentos(self, c, q: Questao, questao_id: int) -> None:
        c.execute("DELETE FROM alternativas WHERE questao_id = ?", (questao_id,))
        for letra, texto in zip(letras(len(q.alternativas)), q.alternativas):
            c.execute("INSERT INTO alternativas (questao_id, letra, texto) VALUES (?, ?, ?)",
                      (questao_id, letra, texto))
        c.execute("DELETE FROM questao_assuntos WHERE questao_id = ?", (questao_id,))
        for aid in q.assunto_ids:
            c.execute("INSERT INTO questao_assuntos (questao_id, assunto_id) VALUES (?, ?)",
                      (questao_id, aid))
        c.execute("DELETE FROM questao_tags WHERE questao_id = ?", (questao_id,))
        for nome in q.tags:
            r = c.execute("SELECT id FROM tags WHERE nome = ? COLLATE NOCASE", (nome,)).fetchone()
            tag_id = r["id"] if r else c.execute(
                "INSERT INTO tags (nome) VALUES (?)", (nome,)).lastrowid
            c.execute("INSERT OR IGNORE INTO questao_tags (questao_id, tag_id) VALUES (?, ?)",
                      (questao_id, tag_id))

    def _checar_assuntos(self, c, assunto_ids: list[int]) -> None:
        marcas = ",".join("?" * len(assunto_ids))
        n = c.execute(f"SELECT COUNT(*) FROM assuntos WHERE id IN ({marcas})",
                      assunto_ids).fetchone()[0]
        if n != len(assunto_ids):
            raise ErroValidacao(["Algum assunto escolhido não existe mais."])

    def criar_questao(self, q: Questao) -> int:
        q = self._preparar(q)
        with self.db.conectar() as c:
            return self._inserir_questao(c, q)

    def _inserir_questao(self, c, q: Questao) -> int:
        hash_ = self._hash(q.enunciado)
        self._checar_assuntos(c, q.assunto_ids)
        cur = c.execute(
            """INSERT INTO questoes
               (tipo, enunciado, gabarito, comentario, referencia, url_origem, dificuldade,
                banca_id, concurso, ano, cargo, observacoes, hash_enunciado, texto_busca,
                texto_comparacao, arquivada)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (q.tipo, q.enunciado, q.gabarito, q.comentario, q.referencia, q.url_origem,
             q.dificuldade, self._resolver_banca(c, q.banca), q.concurso, q.ano, q.cargo,
             q.observacoes, hash_, self._texto_busca(q), self._texto_comparacao(q), int(q.arquivada)),
        )
        qid = cur.lastrowid
        self._gravar_relacionamentos(c, q, qid)
        return qid

    def atualizar_questao(self, q: Questao) -> None:
        if q.id is None:
            raise ErroNegocio("Questão sem ID: use criar_questao.")
        q = self._preparar(q)
        hash_ = self._hash(q.enunciado)
        with self.db.conectar() as c:
            if not c.execute("SELECT 1 FROM questoes WHERE id = ?", (q.id,)).fetchone():
                raise ErroNegocio("Questão não encontrada.")
            self._checar_assuntos(c, q.assunto_ids)
            c.execute(
                """UPDATE questoes SET tipo=?, enunciado=?, gabarito=?, comentario=?, referencia=?,
                          url_origem=?, dificuldade=?, banca_id=?, concurso=?, ano=?, cargo=?,
                          observacoes=?, hash_enunciado=?, texto_busca=?, texto_comparacao=?,
                          atualizado_em = strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime')
                    WHERE id = ?""",
                (q.tipo, q.enunciado, q.gabarito, q.comentario, q.referencia, q.url_origem,
                 q.dificuldade, self._resolver_banca(c, q.banca), q.concurso, q.ano, q.cargo,
                 q.observacoes, hash_, self._texto_busca(q), self._texto_comparacao(q), q.id),
            )
            self._gravar_relacionamentos(c, q, q.id)

    def definir_arquivada(self, questao_id: int, arquivada: bool) -> None:
        """Arquivar/restaurar. Nada é apagado; histórico e anexos permanecem."""
        with self.db.conectar() as c:
            r = c.execute("SELECT mesclada_em_id, tipo, gabarito FROM questoes WHERE id = ?",
                          (questao_id,)).fetchone()
            if not r:
                raise ErroNegocio("Questão não encontrada.")
            if not arquivada and r["mesclada_em_id"]:
                raise ErroNegocio(f"Esta questão foi mesclada na #{r['mesclada_em_id']} "
                                  "e não pode ser restaurada.")
            if not arquivada and r["tipo"] != "discursiva" and not r["gabarito"]:
                raise ErroNegocio("Esta questão não tem gabarito e deve permanecer arquivada.")
            c.execute("UPDATE questoes SET arquivada = ? WHERE id = ?",
                      (1 if arquivada else 0, questao_id))

    # -------------------------------------------------------------- consulta
    def obter_questao(self, questao_id: int) -> Questao:
        with self.db.conectar() as c:
            return self._carregar(c, questao_id)

    def _carregar(self, c, questao_id: int) -> Questao:
        r = c.execute(
            "SELECT q.*, b.nome AS banca_nome FROM questoes q "
            "LEFT JOIN bancas b ON b.id = q.banca_id WHERE q.id = ?", (questao_id,)
        ).fetchone()
        if not r:
            raise ErroNegocio("Questão não encontrada.")
        alts = [a["texto"] for a in c.execute(
            "SELECT texto FROM alternativas WHERE questao_id = ? ORDER BY letra", (questao_id,))]
        assuntos = [a["assunto_id"] for a in c.execute(
            "SELECT assunto_id FROM questao_assuntos WHERE questao_id = ? ORDER BY assunto_id",
            (questao_id,))]
        tags = [t["nome"] for t in c.execute(
            "SELECT t.nome FROM tags t JOIN questao_tags qt ON qt.tag_id = t.id "
            "WHERE qt.questao_id = ? ORDER BY t.nome", (questao_id,))]
        anexos = [Anexo(a["id"], a["nome_original"], a["caminho"]) for a in c.execute(
            "SELECT id, nome_original, caminho FROM anexos WHERE questao_id = ? ORDER BY id",
            (questao_id,))]
        return Questao(
            tipo=r["tipo"], enunciado=r["enunciado"], gabarito=r["gabarito"], alternativas=alts,
            assunto_ids=assuntos, comentario=r["comentario"], referencia=r["referencia"],
            url_origem=r["url_origem"], dificuldade=r["dificuldade"], banca=r["banca_nome"],
            concurso=r["concurso"], ano=r["ano"], cargo=r["cargo"], observacoes=r["observacoes"],
            tags=tags, id=r["id"], arquivada=bool(r["arquivada"]),
            mesclada_em_id=r["mesclada_em_id"], criado_em=r["criado_em"],
            atualizado_em=r["atualizado_em"], anexos=anexos,
        )

    def condicoes_filtro(self, f: FiltroQuestoes) -> tuple[str, list]:
        """Predicado de consulta compartilhado pelo banco de questões e estatísticas."""
        cond = []
        par: list = []
        if f.arquivadas is not None:
            cond.append("q.arquivada = ?")
            par.append(int(f.arquivadas))
        if f.questao_id is not None:
            cond.append("q.id = ?")
            par.append(f.questao_id)
        for palavra in normalizar(f.texto).split():
            cond.append("q.texto_busca LIKE ?")
            par.append(f"%{palavra}%")
        if f.disciplina_id is not None:
            cond.append("EXISTS (SELECT 1 FROM questao_assuntos qa JOIN assuntos a "
                        "ON a.id = qa.assunto_id WHERE qa.questao_id = q.id "
                        "AND a.disciplina_id = ?)")
            par.append(f.disciplina_id)
        if f.assunto_ids:
            marcas = ",".join("?" * len(f.assunto_ids))
            cond.append("EXISTS (SELECT 1 FROM questao_assuntos qa JOIN assuntos a "
                        f"ON a.id = qa.assunto_id WHERE qa.questao_id = q.id "
                        f"AND (a.id IN ({marcas}) OR a.pai_id IN ({marcas})))")
            par += list(f.assunto_ids) * 2
        if f.banca_id is not None:
            cond.append("q.banca_id = ?")
            par.append(f.banca_id)
        if f.dificuldade:
            cond.append("q.dificuldade = ?")
            par.append(f.dificuldade)
        if f.tipo:
            cond.append("q.tipo = ?")
            par.append(f.tipo)
        if f.ano is not None:
            cond.append("q.ano = ?")
            par.append(f.ano)
        if f.tag:
            cond.append("EXISTS (SELECT 1 FROM questao_tags qt JOIN tags t ON t.id = qt.tag_id "
                        "WHERE qt.questao_id = q.id AND t.nome = ? COLLATE NOCASE)")
            par.append(f.tag)
        return (" AND ".join(cond) or "1=1"), par

    def contar_questoes(self, f: FiltroQuestoes | None = None) -> int:
        where, par = self.condicoes_filtro(f or FiltroQuestoes())
        with self.db.conectar() as c:
            return c.execute(f"SELECT COUNT(*) FROM questoes q WHERE {where}", par).fetchone()[0]

    def listar_questoes(self, f: FiltroQuestoes | None = None, limite: int = 25,
                        deslocamento: int = 0) -> list[dict]:
        where, par = self.condicoes_filtro(f or FiltroQuestoes())
        with self.db.conectar() as c:
            rows = c.execute(
                f"""SELECT q.id, q.enunciado, q.tipo, q.dificuldade, q.concurso, q.ano,
                           q.criado_em, q.arquivada, q.mesclada_em_id, b.nome AS banca,
                           (SELECT group_concat(DISTINCT d.nome)
                              FROM questao_assuntos qa
                              JOIN assuntos a ON a.id = qa.assunto_id
                              JOIN disciplinas d ON d.id = a.disciplina_id
                             WHERE qa.questao_id = q.id) AS disciplinas
                      FROM questoes q LEFT JOIN bancas b ON b.id = q.banca_id
                     WHERE {where} ORDER BY q.id DESC LIMIT ? OFFSET ?""",
                par + [limite, deslocamento],
            ).fetchall()
        return [dict(r) for r in rows]

    def listar_bancas(self) -> list[dict]:
        with self.db.conectar() as c:
            return [dict(r) for r in c.execute("SELECT id, nome FROM bancas ORDER BY nome")]

    def listar_tags(self) -> list[str]:
        with self.db.conectar() as c:
            return [r["nome"] for r in c.execute("SELECT nome FROM tags ORDER BY nome")]

    def listar_anos(self) -> list[int]:
        with self.db.conectar() as c:
            return [r["ano"] for r in c.execute(
                "SELECT DISTINCT ano FROM questoes WHERE ano IS NOT NULL ORDER BY ano DESC")]

    # ----------------------------------------------------------- similaridade
    def buscar_similares(self, q: Questao, limiar: float = LIMIAR_SIMILARIDADE,
                         ignorar_id: int | None = None, limite: int = 5) -> list[Similar]:
        """Questões já cadastradas muito parecidas com `q`.

        Medida: índice de Jaccard entre os conjuntos de palavras de
        (enunciado + alternativas), ignorando acentos, caixa e pontuação:
            semelhança = palavras em comum / palavras distintas no total
        1.0 = mesmo texto; 0.0 = nada em comum. Como as alternativas pesam,
        dois enunciados genéricos ("assinale a correta") com alternativas
        diferentes NÃO são considerados parecidos. Questões já mescladas em
        outras ficam de fora.
        """
        alvo = set(self._texto_comparacao(q).split())
        if not alvo:
            return []
        with self.db.conectar() as c:
            linhas = c.execute(
                "SELECT id, texto_comparacao, arquivada FROM questoes "
                "WHERE mesclada_em_id IS NULL AND id != ?", (ignorar_id or 0,)).fetchall()
        n, achadas = len(alvo), []
        for r in linhas:
            outro = set(r["texto_comparacao"].split())
            m = len(outro)
            if not m or min(n, m) / max(n, m) < limiar:  # atalho: não tem como atingir
                continue
            comum = len(alvo & outro)
            sim = comum / (n + m - comum)
            if sim >= limiar:
                achadas.append(Similar(r["id"], sim, bool(r["arquivada"])))
        achadas.sort(key=lambda x: x.similaridade, reverse=True)
        return achadas[:limite]

    def mesclar_questoes(self, manter_id: int, descartar_id: int) -> list[str]:
        """Junta `descartar` em `manter`. Nada é apagado.

        - `manter` conserva seus campos; campos vazios são preenchidos com os da outra;
          comentário/observações diferentes são somados (com a origem indicada).
        - Assuntos, tags e anexos são unidos.
        - `descartar` fica ARQUIVADA e aponta para `manter` (mesclada_em_id).
        - As tentativas de `descartar` passam para `manter`, preservando a correção original.
        Retorna avisos (ex.: gabaritos diferentes) para a interface exibir.
        """
        if manter_id == descartar_id:
            raise ErroNegocio("Escolha duas questões diferentes.")
        avisos: list[str] = []
        with self.db.conectar() as c:
            mr = c.execute("SELECT * FROM questoes WHERE id = ?", (manter_id,)).fetchone()
            dr = c.execute("SELECT * FROM questoes WHERE id = ?", (descartar_id,)).fetchone()
            if not mr or not dr:
                raise ErroNegocio("Questão não encontrada.")
            for r in (mr, dr):
                if r["mesclada_em_id"]:
                    raise ErroNegocio(f"A questão #{r['id']} já foi mesclada na "
                                      f"#{r['mesclada_em_id']}.")
            if (mr["tipo"], mr["gabarito"]) != (dr["tipo"], dr["gabarito"]):
                avisos.append(
                    f"Os gabaritos/tipos eram diferentes (#{manter_id}: {mr['gabarito']}; "
                    f"#{descartar_id}: {dr['gabarito']}). Foi mantido o da #{manter_id}; "
                    "confira.")
            novos: dict[str, object] = {}
            for campo in ("banca_id", "concurso", "ano", "cargo", "referencia", "url_origem"):
                if mr[campo] in (None, "") and dr[campo] not in (None, ""):
                    novos[campo] = dr[campo]
            for campo in ("comentario", "observacoes"):
                a, b = (mr[campo] or "").strip(), (dr[campo] or "").strip()
                if b and not a:
                    novos[campo] = b
                elif b and normalizar(a) != normalizar(b):
                    novos[campo] = f"{a}\n\n[Da questão #{descartar_id}]\n{b}"
            if novos:
                sets = ", ".join(f"{campo} = ?" for campo in novos)  # nomes fixos acima
                c.execute(f"UPDATE questoes SET {sets} WHERE id = ?",
                          [*novos.values(), manter_id])
            c.execute("INSERT OR IGNORE INTO questao_assuntos (questao_id, assunto_id) "
                      "SELECT ?, assunto_id FROM questao_assuntos WHERE questao_id = ?",
                      (manter_id, descartar_id))
            c.execute("INSERT OR IGNORE INTO questao_tags (questao_id, tag_id) "
                      "SELECT ?, tag_id FROM questao_tags WHERE questao_id = ?",
                      (manter_id, descartar_id))
            c.execute("UPDATE anexos SET questao_id = ? WHERE questao_id = ?",
                      (manter_id, descartar_id))
            c.execute("UPDATE tentativas SET questao_id = ? WHERE questao_id = ?",
                      (manter_id, descartar_id))
            c.execute("UPDATE questoes SET arquivada = 1, mesclada_em_id = ?, "
                      "mesclada_em = strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime') "
                      "WHERE id = ?", (manter_id, descartar_id))
            q = self._carregar(c, manter_id)
            c.execute("UPDATE questoes SET texto_busca = ?, texto_comparacao = ?, "
                      "atualizado_em = strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime') "
                      "WHERE id = ?",
                      (self._texto_busca(q), self._texto_comparacao(q), manter_id))
        return avisos

    # --------------------------------------------------------------- anexos
    def adicionar_anexo(self, questao_id: int, nome_original: str, conteudo: bytes) -> int:
        ext = Path(nome_original).suffix.lower()
        if ext not in EXTENSOES_ANEXO:
            raise ErroNegocio("Tipo de arquivo não permitido. Use: "
                              + ", ".join(sorted(EXTENSOES_ANEXO)))
        if not conteudo:
            raise ErroNegocio("Arquivo vazio.")
        if len(conteudo) > TAMANHO_MAX_ANEXO:
            raise ErroNegocio("Arquivo maior que 20 MB.")
        seguro = re.sub(r"[^\w\-]", "_", Path(nome_original).stem)[:60] or "anexo"
        relativo = Path("anexos") / str(questao_id) / f"{uuid.uuid4().hex[:8]}_{seguro}{ext}"
        destino = self.dados_dir / relativo
        with self.db.conectar() as c:
            if not c.execute("SELECT 1 FROM questoes WHERE id = ?", (questao_id,)).fetchone():
                raise ErroNegocio("Questão não encontrada.")
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(conteudo)
            try:
                return c.execute(
                    "INSERT INTO anexos (questao_id, nome_original, caminho) VALUES (?, ?, ?)",
                    (questao_id, nome_original, relativo.as_posix()),
                ).lastrowid
            except BaseException:
                destino.unlink(missing_ok=True)
                raise

    def caminho_anexo(self, anexo: Anexo) -> Path:
        caminho = (self.dados_dir / anexo.caminho).resolve()
        if self.dados_dir.resolve() not in caminho.parents:
            raise ErroNegocio("Caminho de anexo inválido.")
        return caminho

    def remover_anexo(self, anexo_id: int) -> None:
        with self.db.conectar() as c:
            r = c.execute("SELECT caminho FROM anexos WHERE id = ?", (anexo_id,)).fetchone()
            if not r:
                raise ErroNegocio("Anexo não encontrado.")
            c.execute("DELETE FROM anexos WHERE id = ?", (anexo_id,))
        (self.dados_dir / r["caminho"]).unlink(missing_ok=True)
