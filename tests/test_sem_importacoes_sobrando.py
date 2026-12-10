"""Revisão do código, I4 (10/12/2026): nenhuma importação sem uso nos pacotes do programa e nas ferramentas.

Importação sobrando esconde dependência morta e faz conflito entre threads (a linha muda sem ninguém usar o nome).
Os `__init__.py` ficam fora: lá importar sem usar é reexportar. O verificador é o ruff (regra F401), que vem no
`requirements-dev.txt`. Para corrigir: `python -m ruff check --select F401 --fix --exclude __init__.py <pasta>`.
"""

import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def test_sem_importacao_sem_uso():
    r = subprocess.run([sys.executable, "-m", "ruff", "check", "--no-cache", "--select", "F401", "--exclude",
                        "__init__.py", "--output-format", "concise", "estructo", "estructo_ui", "tools"],
                       cwd=RAIZ, capture_output=True, text=True)
    assert "No module named ruff" not in r.stderr, "ruff faltando: pip install -r requirements-dev.txt"
    assert r.returncode == 0, r.stdout[-3000:]
