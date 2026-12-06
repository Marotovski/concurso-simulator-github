# Arquitetura — Concurso Simulator

## 1. Arquitetura

Três camadas, com dependência em um único sentido (de cima para baixo):

    Interface (app.py, pages/, ui/)      ← única camada que conhece o Streamlit
            │ chama
    Serviços (services/)                 ← regras de negócio, validações, estatísticas
            │ usa
    Dados (database/, models/)           ← SQLite, migrações, estruturas de dados

- `services/` e `models/` nunca importam Streamlit. Uma interface nova (web própria, desktop,
  linha de comando) reutiliza os serviços sem tocar no banco.
- Os dados ficam em pasta própria fora do código (`~/BancoQuestoes`), então atualizar ou
  reinstalar o programa nunca afeta as questões.
- Cada operação abre uma conexão curta com SQLite (`PRAGMA foreign_keys = ON`) e usa
  transação: tudo grava ou nada grava.

## 2. Modelo relacional

Etapa 1 (implementado, migração 001):

    disciplinas(id, nome UNIQUE, ordem, peso, criado_em)
    assuntos(id, disciplina_id→disciplinas, pai_id→assuntos NULL, nome, ordem, peso, criado_em)
        -- pai_id NULL = assunto; pai_id preenchido = subassunto (2 níveis)
    bancas(id, nome UNIQUE)
    questoes(id, tipo, enunciado, gabarito, comentario, referencia, url_origem, dificuldade,
             banca_id→bancas, concurso, ano, cargo, observacoes,
             hash_enunciado, texto_busca, arquivada, criado_em, atualizado_em,
             texto_comparacao,                      -- migração 002/003: enunciado+alternativas normalizados
             mesclada_em_id→questoes, mesclada_em)  -- migração 002: questão absorvida por outra
    alternativas(id, questao_id→questoes, letra, texto)           UNIQUE(questao_id, letra)
    questao_assuntos(questao_id→questoes, assunto_id→assuntos)    N:N, PK composta
    tags(id, nome UNIQUE)  /  questao_tags(questao_id, tag_id)    N:N
    anexos(id, questao_id→questoes, nome_original, caminho)       caminho RELATIVO
    configuracoes(chave PK, valor)

Etapa 2 (implementada, migração 004):

    -- Etapa 2 (modos definidos pelo usuário)
    sessoes(id, modo[com_consulta|sem_consulta], iniciada_em, finalizada_em, filtros_json, nome NULL)
    sessao_questoes(sessao_id→sessoes, ordem, questao_id→questoes)
    tentativas(id, questao_id→questoes RESTRICT, sessao_id→sessoes, respondida_em,
               ordem, resposta, correta, gabarito_na_epoca, comentario_na_epoca, tempo_segundos,
               confianca[baixa|media|alta], observacao, motivo_erro)
    -- Com consulta: gabarito e comentário aparecem após cada resposta e a questão pode ser
    -- editada na hora. Sem consulta: usuário define quantidade e disciplinas, o gabarito só
    -- aparece no fim. Estatísticas: por padrão só "sem consulta"; filtro permite incluir as
    -- "com consulta". Simulados (Etapa 5) = sessões sem consulta + nome, tempo limite e
    -- comparação, sem criar um segundo mecanismo.
    -- A mesclagem move as tentativas para a questão que ficou, sem alterar as correções
    -- registradas nem a ordem das questões na sessão.

Previsto para as próximas etapas:

    -- Etapa 3
    classificacoes(id, nome, ordem)                  -- editáveis: Revisar, Erro conceitual...
    questao_classificacoes(questao_id, classificacao_id, definida_em)
    -- usa configuracoes para os pesos da fórmula de prioridade
    -- Etapa 5
    simulados(id, nome, criado_em, iniciado_em, finalizado_em, tempo_limite_min, filtros_json)
    simulado_questoes(simulado_id, questao_id, ordem, marcada_revisao)

## 3. Estrutura de diretórios

    concurso-simulator/
    ├── app.py, config.py, requirements.txt, README.md, iniciar.bat/.sh
    ├── database/   connection.py, migrations.py, migrations/001_fundacao.sql
    ├── models/     question.py, subject.py            (+ attempt.py, simulation.py depois)
    ├── services/   question_service.py, subject_service.py, erros.py
    │               (+ statistics, review, simulation, backup nas etapas seguintes)
    ├── pages/      questions.py, add_question.py, subjects.py, settings.py
    │               (+ solve_questions, error_notebook, reviews, simulations, statistics, dashboard)
    ├── ui/         contexto.py, componentes.py, formatacao.py
    ├── tests/      base.py, test_*.py
    └── docs/       ARQUITETURA.md

Diferenças em relação ao sugerido: no lugar de um `schema.sql` único há uma pasta
`database/migrations/` (o esquema atual = soma das migrações); e `ui/` concentra o que é
específico do Streamlit mas compartilhado entre páginas.

## 4. Fluxo de navegação

Menu lateral (Streamlit `st.navigation`):
Dashboard · Banco de questões · Cadastrar questão · Resolver questões · Caderno de erros ·
Revisões · Simulados · Estatísticas · Disciplinas e assuntos · Configurações e backup.
Estão ativas: Banco de questões, Cadastrar questão, Resolver questões, Estatísticas,
Disciplinas e assuntos e Configurações. As estatísticas foram adiantadas antes da revisão.

Atalhos: *Banco de questões → Editar* abre o formulário preenchido. Ao salvar uma questão nova,
o formulário limpa mantendo (opcionalmente) banca/concurso/ano/cargo/assuntos, para cadastrar
uma prova inteira em sequência. Estatísticas → clicar em disciplina/assunto abrirá o Banco de
questões já filtrado (Etapa 4).

## 5. Dependências

- Python ≥ 3.9; SQLite (já vem no Python).
- Streamlit ≥ 1.40. As estatísticas usam os gráficos Vega-Lite do próprio Streamlit.
- Sem APIs externas, sem nuvem, sem contas. Testes usam só a biblioteca padrão (`unittest`).

## 6. Plano incremental

1. **Fundação** (esta entrega): estrutura, migrações, cadastro/edição/consulta, assuntos.
2. **Resolução**: `tentativas`, tela de resolução, filtros, gabarito/comentário, histórico.
3. **Revisão**: caderno de erros, classificações editáveis, fila por prioridade (fórmula
   de soma ponderada, pesos configuráveis e explicados na tela).
4. **Estatísticas** (implementada): atividade por dia, evolução de volume e acerto,
   resultados por matéria e assunto, abertura do banco com filtros, e demonstração
   em SQLite temporário. Sessões sem consulta abertas só entram na taxa após finalização.
5. **Simulados**: configuração, execução, correção, histórico comparável.
6. **Backup e acabamento**: backup/restauração validada, exportação CSV/JSON, backup
   automático periódico, documentação final.

## 7. Decisões que afetam a preservação dos dados

1. **Dados fora do código.** Pasta própria, caminho exibido na tela, configurável.
2. **SQLite, um arquivo, formato estável e legível por qualquer ferramenta.** Mesmo sem este
   programa, o banco abre em qualquer visualizador SQLite.
3. **Migrações versionadas e transacionais** (`PRAGMA user_version`; `.sql` ou `.py`), com cópia de segurança
   automática antes de alterar um banco existente e recusa de bancos mais novos que o código.
4. **Nada é apagado por engano.** Questões são *arquivadas*, não excluídas. Chaves
   estrangeiras `RESTRICT` no próprio banco impedem remover assunto/disciplina/banca em uso
   (testado inclusive por SQL direto). A interface mantém o arquivamento em vez da exclusão,
   e o banco protege questões ligadas a sessões ou tentativas.
5. **Disciplina derivada dos assuntos.** A questão aponta para assuntos; a disciplina vem
   deles. Reorganizar a árvore (mover/mesclar) não deixa questão inconsistente ou órfã, e
   permite questão em mais de um assunto/disciplina.
6. **Histórico imutável (Etapa 2).** A tentativa guarda `correta` e `gabarito_na_epoca`
   calculados no momento: corrigir um gabarito depois não reescreve o passado
   silenciosamente. Tentativas referenciam o ID da questão (nunca muda) e a *letra* escolhida,
   não o ID da alternativa.
7. **Anexos com caminho relativo** dentro da pasta de dados: a pasta inteira é portátil
   (copiar para outro computador funciona).
8. **Datas em ISO 8601 no banco**, exibidas como DD/MM/AAAA só na interface.
9. **Questões parecidas são avisadas, nunca bloqueadas.** Semelhança de Jaccard entre as
   palavras de enunciado + alternativas (limite 70%), sem acento/caixa/pontuação. Enunciados
   genéricos com alternativas diferentes não disparam o alerta. O usuário escolhe: salvar
   separado ou mesclar.
   **Mesclar não apaga**: a questão absorvida fica arquivada e aponta para a que ficou
   (`mesclada_em_id`); assuntos, tags, anexos e comentários são unidos.
   (`hash_enunciado` continua gravado, sem uso no momento.)
10. **Busca** por coluna normalizada (`texto_busca`), de modo que "administração" encontra
    "ADMINISTRACAO"; medido com 20 mil questões: consultas na casa de milissegundos.
