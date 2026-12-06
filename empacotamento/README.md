# Gerar a versão portátil para Windows

No Windows x64, use Python 3.11 ou superior com pip e o compilador C# do .NET Framework
(presente nas instalações Windows usadas para gerar este pacote). Na raiz do código:

```powershell
py -3 empacotamento\gerar_windows.py
```

A geração usa internet para baixar o runtime oficial do Python e os pacotes do PyPI.
O script verifica o SHA-256 do runtime, inclui a prova de exemplo e exclui arquivos
pessoais por construção: só copia os arquivos de código, configuração e exemplo
listados no script. As licenças de terceiros acompanham o runtime e os pacotes.

O ZIP e o SHA-256 ficam em `dist`. Publique o ZIP como anexo de uma **Release** do
GitHub. Mantenha a pasta `dist` fora do repositório e distribua o ZIP completo.
O executável usa as pastas `app` e `runtime` que vêm junto dele.
