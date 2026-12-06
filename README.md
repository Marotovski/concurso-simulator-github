# Concurso Simulator

**[⬇ Baixar Concurso Simulator para Windows 64 bits](https://github.com/Marotovski/concurso-simulator-github/releases/download/v0.1.0-alpha.2/Concurso-Simulator-0.1.0-alpha.2-windows-x64.zip)** · [Ver a release](https://github.com/Marotovski/concurso-simulator-github/releases/tag/v0.1.0-alpha.2)

Aplicativo gratuito para estudar para concursos. Organize suas questões, pratique com ou sem consulta e acompanhe seus acertos por matéria. O programa abre no navegador do computador e guarda seus dados localmente.

## Baixar e usar no Windows

**Versão de teste: `0.1.0-alpha.2` · Windows 10/11 de 64 bits (x64).**

1. Use o link **Baixar Concurso Simulator para Windows 64 bits** acima. O arquivo **Source code (zip)** não inclui o executável.
2. Clique com o botão direito no ZIP e escolha **Extrair tudo**. Abra a pasta extraída.
3. Dê dois cliques em **Concurso Simulator.exe**. Na primeira abertura, escolha **Começar com a prova de exemplo** ou **Começar com banco vazio**.

O pacote vem pronto para usar: sem instalação, Python separado, conta ou conexão com a internet durante o uso. Para fechar, clique em **Encerrar** na pequena janela do aplicativo. Se fechar a aba do navegador por engano, use **Abrir no navegador** nessa mesma janela.

## O que dá para fazer

- **Banco de questões:** cadastre e filtre por disciplina, assunto, banca, ano, dificuldade e tags. Anexe imagens ou PDFs, encontre itens semelhantes e arquive o que não quer sortear.
- **Resolver questões:** monte sessões equilibradas por matéria e, se quiser, embaralhe questões e alternativas. **Com consulta** mostra a correção após cada resposta; **Sem consulta** mostra ao finalizar. Use o mapa de respostas para revisar erros.
- **Estatísticas:** acompanhe o calendário de atividade, a evolução dos acertos e o desempenho por matéria, assunto e questão. Na ficha da questão, consulte tentativas e observações. Há também uma demonstração com seis meses de dados fictícios.

A prova de exemplo traz **40 questões de Analista Fiscal Tributário da Prefeitura de Caraúbas (PB), Edital 01/2024, FACET Concursos**, com gabarito final. Duas foram anuladas e ficam arquivadas. A base não inclui histórico pessoal. A importação automática de provas em PDF ainda não está disponível.

## Seus dados e atualizações

Na versão portátil, a pasta **`BancoQuestoes`** aparece ao lado do executável depois de escolher como começar. Ela guarda o banco, os anexos e os backups. A tela **Configurações e backup** mostra o caminho em uso.

- **Atualizar:** feche o programa, extraia a nova versão em outra pasta e copie a pasta `BancoQuestoes` inteira para junto do novo executável antes de abri-lo.
- **Fazer backup:** com o programa fechado, copie a pasta `BancoQuestoes` inteira para outro local.
- **Começar do zero sem apagar nada:** extraia o pacote em outra pasta e escolha **Começar com banco vazio**. Cada pasta extraída mantém um banco independente.

## Rodar a partir do código

Estes passos são para desenvolvimento e para quem usa Linux ou macOS. Instale Python 3.11 ou superior. No Windows, abra `iniciar.bat`; no Linux/macOS, rode `bash iniciar.sh`. O primeiro uso do código precisa de internet para instalar as dependências. A versão portátil do Windows já inclui essas dependências.

A cópia de publicação roda em modo portátil por padrão. Uma instalação de desenvolvimento sem o arquivo `modo-portatil.txt` usa a pasta `BancoQuestoes` no perfil do usuário. Ao rodar a partir do código, a variável `BANCO_QUESTOES_DIR` permite escolher outro local.

Com o ambiente criado pelo launcher, os testes podem ser executados a partir da raiz do código:

```text
Windows:   .venv-atual\Scripts\python.exe -m unittest discover -s tests
Linux/mac: .venv-atual/bin/python -m unittest discover -s tests
```

Para gerar um novo pacote Windows, veja [como empacotar](empacotamento/README.md). Para entender o código e as etapas futuras, veja a [arquitetura](docs/ARQUITETURA.md).
