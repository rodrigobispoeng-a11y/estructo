"""Ambiente Python do CI reaproveitado entre execuções no runner (27/11/2026).

Antes, cada execução criava `.venv-ci` do zero e reinstalava tudo (cerca de 1 min 20 s por execução no Predator). Agora o
ambiente fica na pasta de ferramentas do runner (`RUNNER_TOOL_CACHE`, uma por runner, persiste entre execuções), numa
subpasta com o hash dos arquivos de requisitos e da versão do Python: mudou um requisito, nasce um ambiente novo e os
antigos são apagados. O arquivo `pronto.txt` só é gravado depois do `pip install` completo; ambiente sem ele (instalação
interrompida) é refeito.

Uso no CI: `py -3.13 tools/ci/venv_ci.py` grava `PY=<python do ambiente>` em `GITHUB_ENV`. Só biblioteca padrão.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
REQUISITOS = ("requirements.txt", "requirements-dev.txt")


def chave_do_ambiente(raiz: Path = RAIZ, versao: str = sys.version) -> str:
    """Hash curto dos requisitos e da versão do Python; muda quando qualquer um muda."""
    h = hashlib.sha256(versao.encode())
    for nome in REQUISITOS:
        h.update(nome.encode())
        h.update((raiz / nome).read_bytes())
    return h.hexdigest()[:16]


def python_do_ambiente(pasta: Path) -> Path:
    return pasta / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def preparar(base: Path, raiz: Path = RAIZ) -> Path:
    """Devolve o python do ambiente da chave atual, criando-o se preciso, e apaga os ambientes de chaves antigas."""
    base.mkdir(parents=True, exist_ok=True)
    chave = chave_do_ambiente(raiz)
    pasta = base / chave
    for velha in base.iterdir():
        if velha.is_dir() and velha.name != chave:
            shutil.rmtree(velha, ignore_errors=True)
    if not (pasta / "pronto.txt").exists():
        shutil.rmtree(pasta, ignore_errors=True)
        subprocess.run([sys.executable, "-m", "venv", str(pasta)], check=True)
        py = python_do_ambiente(pasta)
        subprocess.run([str(py), "-m", "pip", "install", "-q", "-r", str(raiz / "requirements-dev.txt")],
                       check=True, cwd=raiz)
        (pasta / "pronto.txt").write_text(chave, encoding="utf-8")
        print(f"ambiente novo: {pasta}")
    else:
        print(f"ambiente reaproveitado: {pasta}")
    return python_do_ambiente(pasta)


def main() -> int:
    base = Path(os.environ.get("RUNNER_TOOL_CACHE") or (RAIZ / ".cache-ci")) / "estructo-venv"
    py = preparar(base)
    destino = os.environ.get("GITHUB_ENV")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            f.write(f"PY={py}\n")
    print(f"PY={py}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
