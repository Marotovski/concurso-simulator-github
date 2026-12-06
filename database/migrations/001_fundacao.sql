-- Migração 001 — Fundação (Etapa 1)
-- Questões, disciplinas/assuntos, bancas, tags e anexos.
-- Datas são guardadas em ISO 8601 (AAAA-MM-DDTHH:MM:SS); a interface exibe DD/MM/AAAA.

CREATE TABLE configuracoes (
    chave TEXT PRIMARY KEY,
    valor TEXT
);

CREATE TABLE disciplinas (
    id        INTEGER PRIMARY KEY,
    nome      TEXT    NOT NULL,
    ordem     INTEGER NOT NULL DEFAULT 0,
    peso      INTEGER NOT NULL DEFAULT 3 CHECK (peso BETWEEN 1 AND 5),  -- importância no edital
    criado_em TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'))
);
CREATE UNIQUE INDEX ux_disciplinas_nome ON disciplinas (nome COLLATE NOCASE);

-- Assunto (pai_id NULL) e Subassunto (pai_id = assunto) na mesma tabela.
CREATE TABLE assuntos (
    id            INTEGER PRIMARY KEY,
    disciplina_id INTEGER NOT NULL REFERENCES disciplinas (id) ON DELETE RESTRICT,
    pai_id        INTEGER REFERENCES assuntos (id) ON DELETE RESTRICT,
    nome          TEXT    NOT NULL,
    ordem         INTEGER NOT NULL DEFAULT 0,
    peso          INTEGER NOT NULL DEFAULT 3 CHECK (peso BETWEEN 1 AND 5),
    criado_em     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'))
);
CREATE UNIQUE INDEX ux_assuntos_nome
    ON assuntos (disciplina_id, COALESCE(pai_id, 0), nome COLLATE NOCASE);
CREATE INDEX ix_assuntos_pai ON assuntos (pai_id);

CREATE TABLE bancas (
    id   INTEGER PRIMARY KEY,
    nome TEXT NOT NULL
);
CREATE UNIQUE INDEX ux_bancas_nome ON bancas (nome COLLATE NOCASE);

CREATE TABLE questoes (
    id             INTEGER PRIMARY KEY,
    tipo           TEXT    NOT NULL CHECK (tipo IN ('multipla_escolha', 'verdadeiro_falso', 'discursiva')),
    enunciado      TEXT    NOT NULL,
    gabarito       TEXT,              -- letra (A, B, ...), 'V'/'F', ou texto-modelo (discursiva)
    comentario     TEXT,
    referencia     TEXT,              -- bibliografia ou legislação
    url_origem     TEXT,
    dificuldade    TEXT    NOT NULL DEFAULT 'medio' CHECK (dificuldade IN ('facil', 'medio', 'dificil')),
    banca_id       INTEGER REFERENCES bancas (id) ON DELETE RESTRICT,
    concurso       TEXT,              -- concurso/instituição de origem
    ano            INTEGER,
    cargo          TEXT,
    observacoes    TEXT,
    hash_enunciado TEXT    NOT NULL,  -- detecção de duplicatas
    texto_busca    TEXT    NOT NULL,  -- texto normalizado (sem acento/caixa) para busca
    arquivada      INTEGER NOT NULL DEFAULT 0 CHECK (arquivada IN (0, 1)),
    criado_em      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime')),
    atualizado_em  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'))
);
CREATE INDEX ix_questoes_hash     ON questoes (hash_enunciado);
CREATE INDEX ix_questoes_banca    ON questoes (banca_id);
CREATE INDEX ix_questoes_arquivada ON questoes (arquivada);

CREATE TABLE alternativas (
    id          INTEGER PRIMARY KEY,
    questao_id  INTEGER NOT NULL REFERENCES questoes (id) ON DELETE CASCADE,
    letra       TEXT    NOT NULL,
    texto       TEXT    NOT NULL,
    UNIQUE (questao_id, letra)
);

-- Uma questão pode pertencer a vários assuntos (inclusive de disciplinas diferentes).
-- A disciplina da questão é sempre derivada dos assuntos: reorganizar a árvore
-- nunca deixa uma questão "órfã" nem inconsistente.
CREATE TABLE questao_assuntos (
    questao_id INTEGER NOT NULL REFERENCES questoes (id) ON DELETE CASCADE,
    assunto_id INTEGER NOT NULL REFERENCES assuntos (id) ON DELETE RESTRICT,
    PRIMARY KEY (questao_id, assunto_id)
);
CREATE INDEX ix_qa_assunto ON questao_assuntos (assunto_id);

CREATE TABLE tags (
    id   INTEGER PRIMARY KEY,
    nome TEXT NOT NULL
);
CREATE UNIQUE INDEX ux_tags_nome ON tags (nome COLLATE NOCASE);

CREATE TABLE questao_tags (
    questao_id INTEGER NOT NULL REFERENCES questoes (id) ON DELETE CASCADE,
    tag_id     INTEGER NOT NULL REFERENCES tags (id) ON DELETE CASCADE,
    PRIMARY KEY (questao_id, tag_id)
);

CREATE TABLE anexos (
    id            INTEGER PRIMARY KEY,
    questao_id    INTEGER NOT NULL REFERENCES questoes (id) ON DELETE CASCADE,
    nome_original TEXT    NOT NULL,
    caminho       TEXT    NOT NULL,   -- relativo à pasta de dados (portável)
    criado_em     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'))
);
CREATE INDEX ix_anexos_questao ON anexos (questao_id);

-- Estrutura inicial EDITÁVEL (não é definitiva; ajuste conforme o edital).
INSERT INTO disciplinas (nome, ordem) VALUES
    ('Direito Tributário', 1), ('Legislação Tributária Municipal', 2),
    ('Reforma Tributária', 3), ('Direito Constitucional', 4),
    ('Direito Administrativo', 5), ('Processo Administrativo', 6),
    ('Contabilidade Geral', 7), ('Contabilidade Pública', 8),
    ('Auditoria', 9), ('Língua Portuguesa', 10),
    ('Matemática Financeira', 11), ('Estatística', 12),
    ('Finanças Públicas', 13), ('Raciocínio Lógico', 14);

-- Um assunto "Geral" por disciplina, para já poder cadastrar questões
-- antes de detalhar o edital. Pode ser renomeado ou mesclado depois.
INSERT INTO assuntos (disciplina_id, nome, ordem) SELECT id, 'Geral', 0 FROM disciplinas;

INSERT INTO bancas (nome) VALUES ('FCC');
