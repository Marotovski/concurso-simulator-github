"""Gera o ZIP portátil de Windows x64 a partir de uma lista explícita de arquivos."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlretrieve
import zipfile

RAIZ = Path(__file__).resolve().parents[1]
VERSAO = "0.1.0-alpha.2"
PYTHON = "3.14.10"
PYTHON_SHA256 = "90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159"


def gerar(destino: Path) -> None:
    if sys.platform != "win32":
        raise SystemExit("Gere este pacote no Windows.")
    csc = (Path(os.environ["WINDIR"])
           / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe")
    destino.mkdir(parents=True, exist_ok=True)
    nome = f"Concurso-Simulator-{VERSAO}-windows-x64"
    with tempfile.TemporaryDirectory(prefix=".montagem-", dir=destino) as pasta:
        trabalho = Path(pasta)
        pacote = trabalho / "Concurso Simulator"
        app = pacote / "app"
        runtime = pacote / "runtime"
        runtime.mkdir(parents=True)
        app.mkdir()

        arquivo_python = trabalho / "python.zip"
        urlretrieve(
            f"https://www.python.org/ftp/python/{PYTHON}/python-{PYTHON}-embed-amd64.zip",
            arquivo_python,
        )
        with arquivo_python.open("rb") as arquivo:
            if hashlib.file_digest(arquivo, "sha256").hexdigest() != PYTHON_SHA256:
                raise SystemExit("O arquivo do Python não corresponde ao SHA-256 oficial.")
        with zipfile.ZipFile(arquivo_python) as zip_python:
            zip_python.extractall(runtime)
        (runtime / "python314._pth").write_text("python314.zip\n.\npackages\n", encoding="ascii")
        subprocess.run([
            sys.executable, "-m", "pip", "--isolated", "--disable-pip-version-check",
            "install", "--index-url", "https://pypi.org/simple", "--no-compile",
            "--platform", "win_amd64", "--implementation", "cp", "--python-version", "3.14",
            "--abi", "cp314", "--only-binary=:all:", "--target", str(runtime / "packages"),
            "-r", str(RAIZ / "empacotamento" / "requirements-windows.txt"),
        ], check=True)

        for arquivo in ("app.py", "config.py"):
            shutil.copy2(RAIZ / arquivo, app / arquivo)
        for pasta_app in ("database", "models", "pages", "services", "ui"):
            origem = RAIZ / pasta_app
            for arquivo in origem.rglob("*"):
                if arquivo.suffix in (".py", ".sql") and "__pycache__" not in arquivo.parts:
                    copia = app / arquivo.relative_to(RAIZ)
                    copia.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(arquivo, copia)
        for relativo in (".streamlit/config.toml", "dados_exemplo/caraubas_01_2024.json"):
            copia = app / relativo
            copia.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(RAIZ / relativo, copia)
        shutil.copy2(RAIZ / "LICENSE", pacote / "LICENSE")
        shutil.copy2(RAIZ / "empacotamento" / "LEIA-ME.txt", pacote / "LEIA-ME.txt")

        subprocess.run([
            str(csc), "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
            "/codepage:65001", "/reference:System.Drawing.dll", "/reference:System.Windows.Forms.dll",
            f"/out:{pacote / 'Concurso Simulator.exe'}",
            str(RAIZ / "empacotamento" / "Launcher.cs"),
        ], check=True)
        subprocess.run([
            str(runtime / "python.exe"), "-B", "-c",
            "import sqlite3, streamlit; print('SQLite', sqlite3.sqlite_version,"
            " '– Streamlit', streamlit.__version__)",
        ], cwd=app, check=True)
        saida = destino / (nome + ".zip")
        gerado = trabalho / (nome + ".zip")
        with zipfile.ZipFile(gerado, "w", compression=zipfile.ZIP_DEFLATED) as zip_dist:
            for arquivo in pacote.rglob("*"):
                relativo = arquivo.relative_to(pacote)
                # Wrappers de pip não são usados e podem apontar para o Python de build.
                if relativo.parts[:3] in (("runtime", "packages", "bin"),
                                          ("runtime", "packages", "Scripts")):
                    continue
                if arquivo.is_file():
                    zip_dist.write(arquivo, arquivo.relative_to(trabalho))
        gerado.replace(saida)
    with saida.open("rb") as arquivo:
        sha256 = hashlib.file_digest(arquivo, "sha256").hexdigest()
    saida.with_suffix(".zip.sha256").write_text(f"{sha256}  {saida.name}\n", encoding="ascii")
    print(saida)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saida", type=Path, default=RAIZ / "dist")
    gerar(parser.parse_args().saida.resolve())
