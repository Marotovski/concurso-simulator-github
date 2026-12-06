# Concurso Simulator

**Versão alfa para testes: `0.1.0-alpha.1`**

O Concurso Simulator é um aplicativo de estudo para concursos públicos. Monte seu banco
pessoal de questões, faça sessões de resolução e acompanhe o que acertou, onde errou e
quais assuntos merecem revisão. Ele roda no navegador do seu computador e guarda os
dados localmente em SQLite. Depois da instalação, funciona sem internet e sem conta.

- **Organize seu banco:** cadastre, edite e filtre questões por disciplina, assunto,
  banca, ano, dificuldade e tags. Anexe imagens ou PDFs e reúna questões semelhantes.
- **Resolva e corrija:** monte sessões equilibradas por matéria, com embaralhamento
  opcional. No modo **Com consulta**, veja a correção depois de cada resposta. No modo
  **Sem consulta**, confira a correção ao finalizar. Use o mapa para rever acertos e erros.
- **Acompanhe seu histórico:** consulte tentativas, gabaritos da época, confiança, tempo
  e observações acumuladas na ficha de cada questão.
- **Acompanhe o estudo:** veja o calendário de atividade, a evolução dos acertos e
  os resultados por matéria, assunto e questão. Explore o painel com seis meses de
  dados fictícios gerados pelo aplicativo.

Esta versão já serve para estudo pessoal. Ainda é distribuída como código e requer
Python para rodar. O executável para Windows, simulados cronometrados, fila de revisão
e backup, restauração e exportação pela interface estão previstos. Veja o
[plano de desenvolvimento](docs/ARQUITETURA.md).

## Instalação e execução

Requisito: Python 3.11 ou mais novo (https://www.python.org/downloads/).
No Windows, marque "Add Python to PATH" ao instalar.

- **Windows:** dê dois cliques em `iniciar.bat`.
- **Linux/macOS:** `./iniciar.sh`

Na primeira vez ele cria o ambiente `.venv-atual` e instala o Streamlit com a correção de
segurança para Windows (1.54 ou mais novo). Essa etapa precisa de internet.
Depois o navegador abre no endereço local informado no terminal. Para encerrar, feche a janela do terminal.
O aplicativo foi feito para uso no próprio computador; mantenha o acesso restrito a `127.0.0.1`.

Na primeira abertura, escolha uma das opções:

- **Começar com a prova de exemplo:** carrega as 40 questões de **Analista Fiscal Tributário
  da Prefeitura de Caraúbas (PB), Edital 01/2024, FACET Concursos**, com o gabarito oficial
  final. As questões 25 e 35 foram anuladas e ficam arquivadas, fora da resolução. A base
  não vem com histórico, comentários explicativos, anotações de estudo ou bancos pessoais.
- **Começar com banco vazio:** cria apenas a estrutura inicial de disciplinas, sem questões
  nem tentativas. Depois, abra **Cadastrar questão** para adicionar as suas.

Se você já começou com a prova e quiser um banco separado e vazio no Windows:

1. Feche o aplicativo.
2. Abra um Prompt de Comando na pasta onde está o `iniciar.bat`.
3. Digite `set "BANCO_QUESTOES_DIR=%CD%\BancoQuestoesVazio"` e pressione Enter.
   Use um nome de pasta que ainda não tenha um banco criado.
4. Digite `iniciar.bat` nessa mesma janela. Na abertura, escolha **Começar com banco vazio**.
   Para voltar ao banco padrão, abra o `iniciar.bat` fora desse Prompt de Comando.

Mantenha a pasta `BancoQuestoes` ao atualizar o programa para continuar no mesmo banco.

Manualmente:

    python -m venv .venv-atual
    .venv-atual\Scripts\activate    (Linux/macOS: source .venv-atual/bin/activate)
    pip install -r requirements.txt
    streamlit run app.py --server.address 127.0.0.1

## Onde ficam seus dados

O banco, os anexos e os backups ficam em **`BancoQuestoes`, ao lado de `iniciar.bat`**.
Extraia o programa para uma pasta em que você possa gravar arquivos. Cada cópia
usa seu próprio banco por padrão e não procura o banco da pasta de usuário.
A tela *Configurações e backup* mostra o caminho exato.

    BancoQuestoes/
    ├── banco.db      ← o banco (SQLite): questões, assuntos, histórico
    ├── anexos/       ← imagens e PDFs das questões
    └── backups/      ← cópias automáticas feitas antes de atualizações do banco

Para usar outra pasta, defina `BANCO_QUESTOES_DIR` antes de iniciar:

    Windows (cmd):   set BANCO_QUESTOES_DIR=D:\Estudos\BancoQuestoes
    Linux/macOS:     export BANCO_QUESTOES_DIR=~/Estudos/BancoQuestoes

Antes de apagar a pasta do programa, faça uma cópia de `BancoQuestoes`. Para mover uma
instalação, feche o aplicativo e leve essa pasta de dados junto. Ao compartilhar o
projeto, envie o código e a prova de exemplo; deixe de fora suas pastas de dados.

## Backup (até a Etapa 6)

Feche o programa e copie a pasta `BancoQuestoes` inteira para outro lugar (pen drive, nuvem
pessoal). Para restaurar, coloque a cópia de volta no lugar. Faça isso com frequência.
O backup/restauração pela interface e a exportação em CSV/JSON chegam na Etapa 6.

## Atualizar o programa

1. Feche o programa.
2. Substitua os arquivos do programa pela versão nova (não mexa na pasta `BancoQuestoes`).
3. Inicie normalmente. Se o esquema do banco mudou, ele é atualizado automaticamente,
   **depois de uma cópia de segurança** em `BancoQuestoes/backups/`.

O programa se recusa a abrir um banco mais novo que ele mesmo, para não corromper dados.

## Como usar (Etapa 1)

1. **Disciplinas e assuntos:** ajuste a estrutura conforme o edital. Já vêm 14 disciplinas,
   cada uma com um assunto "Geral" que você pode renomear. Cada disciplina e assunto tem um
   *peso* (1–5, importância no edital), usado mais tarde na revisão.
2. **Cadastrar questão:** preencha, escolha um ou mais assuntos e salve. Marque
   "manter banca, concurso, ano…" para cadastrar várias questões da mesma prova em sequência.
   Se já existir questão muito parecida (enunciado + alternativas), o sistema mostra as duas
   lado a lado e você escolhe: salvar mesmo assim ou **mesclar**. Nunca bloqueia.
3. **Banco de questões:** busque (sem diferenciar acentos/maiúsculas), filtre, edite e arquive.
   *Arquivar* esconde a questão sem apagar nada e pode ser desfeito.
   *Similares* lista questões parecidas com a que você está vendo e permite mesclar.
   *Mesclar* arquiva uma das duas (apontando para a outra) e une assuntos, tags, anexos e
   comentários. Não há botão de desfazer.

## Como resolver questões (Etapa 2)

Em **Resolver questões**, escolha as disciplinas e a quantidade de questões. O sorteio
distribui as vagas entre as matérias com questões disponíveis. As questões sorteadas
seguem a ordem de cadastro por padrão. Marque **Embaralhar questões e alternativas** para mudar a
ordem das questões e das alternativas de múltipla escolha só naquela sessão.
**Com consulta** mostra a correção após cada resposta e
permite editar a questão. **Sem consulta** só mostra a correção depois de finalizar.
O histórico permite retomar sessões em andamento e rever resultados no mapa de respostas.
Nas discursivas, a
correção é por comparação com a resposta-modelo, quando cadastrada, sem pontuação automática.
As observações escritas ao responder ficam na ficha da questão, com data e sessão,
junto do comentário cadastrado, se houver.

## Estatísticas e demonstração

Abra **Estatísticas** para ver o calendário de respostas, o volume e a taxa de acerto
por semana ou mês, e os resultados por matéria e assunto. O painel usa os mesmos filtros
do banco de questões e começa no modo **Sem consulta**. Tentativas repetidas entram no
volume; só respostas objetivas corrigidas entram na taxa de acerto.

O calendário usa faixas calculadas a partir dos dias ativos do recorte, com os maiores
volumes em verde mais claro. Veja também a divisão das respostas por resultado e matéria,
o desempenho por dificuldade e confiança, o ritmo por dia da semana e a comparação entre a
primeira e a última resposta em questões repetidas.
Em **Desempenho → Questões**, selecione uma linha para abrir a ficha e ver todo o
histórico da questão, com suas respostas, o gabarito da época, tempo e confiança.

Ative **Mostrar demonstração de seis meses** para explorar dados fictícios em um banco
temporário separado, com rodízio de matérias, dias de pausa e evolução simulada.

## Testes

    python -m unittest discover -s tests -t . -v

(Também funciona com `pytest`.)

Para publicar uma cópia do código, veja o [passo a passo para o GitHub](docs/PUBLICAR_NO_GITHUB.md).

O importador de provas por PDF está previsto. A ideia é extrair texto e alternativas
localmente e mostrar uma prévia para conferência, sem exigir conta ou serviço pago.

## Estrutura do código

    app.py             ponto de entrada e navegação (Streamlit)
    config.py          onde ficam os dados
    database/          conexão SQLite e migrações (database/migrations/NNN_*.sql)
    models/            estruturas de dados (sem acesso a banco ou interface)
    services/          TODA a lógica de negócio (não importa Streamlit)
    pages/             telas (só chamam os serviços)
    ui/                utilitários da interface Streamlit
    tests/             testes automatizados

Regra de ouro: `services/`, `models/` e `database/` nunca importam Streamlit. Trocar a
interface no futuro = reescrever só `pages/` e `ui/`.
