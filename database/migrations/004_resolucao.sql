CREATE TABLE sessoes (
    id INTEGER PRIMARY KEY,
    modo TEXT NOT NULL CHECK (modo IN ('com_consulta', 'sem_consulta')),
    iniciada_em TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime')),
    finalizada_em TEXT,
    filtros_json TEXT NOT NULL,
    nome TEXT
);

CREATE TABLE sessao_questoes (
    sessao_id INTEGER NOT NULL REFERENCES sessoes(id) ON DELETE RESTRICT,
    ordem INTEGER NOT NULL,
    questao_id INTEGER NOT NULL REFERENCES questoes(id) ON DELETE RESTRICT,
    PRIMARY KEY (sessao_id, ordem)
);

CREATE TABLE tentativas (
    id INTEGER PRIMARY KEY,
    questao_id INTEGER NOT NULL REFERENCES questoes(id) ON DELETE RESTRICT,
    sessao_id INTEGER NOT NULL,
    ordem INTEGER NOT NULL,
    respondida_em TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime')),
    resposta TEXT NOT NULL,
    correta INTEGER CHECK (correta IN (0, 1)),
    gabarito_na_epoca TEXT,
    comentario_na_epoca TEXT,
    tempo_segundos INTEGER NOT NULL CHECK (tempo_segundos >= 0),
    confianca TEXT CHECK (confianca IN ('baixa', 'media', 'alta')),
    observacao TEXT,
    motivo_erro TEXT,
    UNIQUE (sessao_id, ordem),
    FOREIGN KEY (sessao_id, ordem) REFERENCES sessao_questoes(sessao_id, ordem)
);

CREATE INDEX idx_tentativas_questao ON tentativas(questao_id);
CREATE INDEX idx_sessao_questoes_questao ON sessao_questoes(questao_id);
