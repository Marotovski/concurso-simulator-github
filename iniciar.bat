@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title Concurso Simulator
echo === Concurso Simulator ===

set "APP_PY=.venv-atual\Scripts\python.exe"
if exist "%APP_PY%" goto dependencias

echo Preparando o ambiente (so na primeira vez, precisa de internet)...
set "PY=py -3"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if not errorlevel 1 goto criar
where python >nul 2>nul
if errorlevel 1 goto sem_python
set "PY=python"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if errorlevel 1 goto sem_python

:criar
%PY% -m venv .venv-atual
if errorlevel 1 goto erro

:dependencias
"%APP_PY%" -c "import sys; sys.exit(sys.version_info < (3, 11))"
if errorlevel 1 goto sem_python
"%APP_PY%" -c "from importlib.metadata import version; import sys; sys.exit(tuple(map(int, version('streamlit').split('.')[:2])) < (1, 54))" >nul 2>nul
if not errorlevel 1 goto rodar
echo Instalando a versao corrigida do Streamlit...
"%APP_PY%" -m pip install --upgrade -r requirements.txt
if errorlevel 1 goto erro

:rodar
echo Abrindo o programa. Para encerrar, feche esta janela.
"%APP_PY%" -m streamlit run app.py --server.address 127.0.0.1
if errorlevel 1 goto erro
goto fim

:sem_python
echo.
echo E necessario instalar Python 3.11 ou mais recente.
echo Instale em https://www.python.org/downloads/ e MARQUE "Add python.exe to PATH".
echo Depois feche esta janela e rode o iniciar.bat de novo.
goto fim

:erro
echo.
echo Ocorreu um erro. Copie as mensagens acima e envie para mim.

:fim
echo.
pause
