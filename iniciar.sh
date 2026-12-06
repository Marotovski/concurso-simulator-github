#!/usr/bin/env bash
# Inicia o Concurso Simulator no Linux/macOS (cria o ambiente na primeira vez).
set -e
cd "$(dirname "$0")"
app_python=.venv-atual/bin/python
if [ ! -x "$app_python" ]; then
    if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
        echo 'Instale Python 3.11 ou mais recente.' >&2
        exit 1
    fi
    python3 -m venv .venv-atual
fi
if ! "$app_python" -c 'from importlib.metadata import version; import sys; sys.exit(tuple(map(int, version("streamlit").split(".")[:2])) < (1, 54))' 2>/dev/null; then
    "$app_python" -m pip install --upgrade -r requirements.txt
fi
exec "$app_python" -m streamlit run app.py --server.address 127.0.0.1
