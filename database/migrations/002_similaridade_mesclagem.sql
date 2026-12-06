-- Migração 002 — Detecção de questões parecidas e mesclagem de questões.
--
-- texto_comparacao: enunciado + alternativas normalizados (sem acento/caixa/pontuação),
--                   usado para medir semelhança. Preenchido pela migração 003.
-- mesclada_em_id:   quando uma questão é mesclada em outra, ela é ARQUIVADA (nunca apagada)
--                   e guarda aqui o ID da questão que a absorveu.
ALTER TABLE questoes ADD COLUMN texto_comparacao TEXT NOT NULL DEFAULT '';
ALTER TABLE questoes ADD COLUMN mesclada_em_id INTEGER REFERENCES questoes (id);
ALTER TABLE questoes ADD COLUMN mesclada_em TEXT;
CREATE INDEX ix_questoes_mesclada ON questoes (mesclada_em_id);
