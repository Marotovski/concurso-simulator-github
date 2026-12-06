# Publicar o Concurso Simulator no GitHub

Use o **GitHub Desktop** no Windows. Instale o aplicativo e entre na sua conta do GitHub.
O GitHub vai hospedar os arquivos do projeto. Quem quiser usar o Concurso Simulator
baixa o código e o executa no próprio computador.

**Description** (texto curto do repositório):

> Aplicativo local para estudar para concursos: organize seu banco de questões, pratique
> com ou sem consulta e acompanhe seu desempenho.

O `README.md` é a apresentação completa do projeto. O GitHub o mostra na página do
repositório.

1. No GitHub Desktop, vá a **File → Add local repository… → Choose…** e selecione
   a pasta da cópia para publicação, `concurso-simulator-github`, onde estão
   `app.py`, `README.md` e `iniciar.bat`.
   Se o Desktop disser que ainda não há repositório ali, clique em
   **Create a repository here**. Mantenha o caminho e o nome local sugeridos,
   bem como os arquivos existentes, inclusive o `.gitignore`.
2. Revise os arquivos em **Changes** antes do primeiro commit (a versão salva no
   seu computador). Devem aparecer o código, os testes e a documentação. A
   pasta de dados `BancoQuestoes`, bancos SQLite, backups, anexos, PDFs pessoais,
   arquivos ZIP, `.venv` e `.venv-atual` devem ficar fora. Não selecione a pasta de cima,
   que contém o ZIP original. Se ainda houver alterações
   a salvar, escreva por exemplo `Versão inicial do Concurso Simulator` e clique em
   **Commit to main**.
3. Clique em **Publish repository**. Use `concurso-simulator` no campo **Name**,
   cole o texto curto em **Description** e confira a conta. Mantenha
   **Keep this code private** marcado para publicar somente para você, ou
   desmarque se já quiser que o repositório seja público. Clique em
   **Publish Repository** para confirmar.
4. Abra **Repository → View on GitHub** e confira se você vê o README, o código
   e a documentação. `dados_exemplo/caraubas_01_2024.json` é o caderno de
   exemplo que acompanha o aplicativo. A demonstração de seis meses é gerada pelo
   código com dados fictícios. Não inclua nenhum arquivo de banco.

Para atualizações, use **Changes → Commit to main → Push origin**. O commit
salva uma versão no seu computador; o push envia essa versão ao GitHub.

## Primeira versão de teste

Quando quiser marcar uma versão, abra **Releases → Draft a new release** no
repositório publicado. Crie a tag `v0.1.0-alpha.1`, dê à release o título
**Concurso Simulator — Alfa 1** e marque **This is a pre-release**.

O `0.1.0` indica desenvolvimento inicial e `alpha.1` identifica a primeira
prévia dessa versão. Uma próxima rodada de teste pode ser `v0.1.0-alpha.2`.
Criar uma release é opcional: o código já fica disponível quando você publica
o repositório.

## Licença

Se quiser permitir que outras pessoas usem, modifiquem e distribuam o código,
escolha uma licença e adicione um arquivo `LICENSE`. A licença MIT é uma opção
permissiva. Tornar o repositório público deixa o código visível; a licença
define as permissões de reutilização.
