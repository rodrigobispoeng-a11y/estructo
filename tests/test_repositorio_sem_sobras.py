"""S5+C5 (revisão do código, 10/12/2026): o repositório (público) não guarda sobras de mesclagem nem arquivos pesados.

O #1105 levou para a main um instalador do ruff (10,6 MB, na raiz) e dois `.orig`; nada barrava. Regra conferida aqui
sobre os arquivos que o git acompanha (`git ls-files`):
- nenhum `*.orig`, `*.rej` (sobras de mesclagem/patch) nem `*.whl` (instalador de pacote);
- nenhum arquivo acima de 5 MB fora de `docs/capturas/`.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
PROIBIDAS = (".orig", ".rej", ".whl")
LIMITE = 5 * 1024 * 1024


def _arquivos() -> list[str]:
    if shutil.which("git") is None or not (RAIZ / ".git").exists():
        pytest.skip("sem git ou fora de um clone")
    r = subprocess.run(["git", "ls-files", "-z"], cwd=RAIZ, capture_output=True, check=True)
    return [p for p in r.stdout.decode("utf-8", "replace").split("\0") if p]


def test_sem_sobras_de_mesclagem_nem_instaladores():
    assert [p for p in _arquivos() if p.lower().endswith(PROIBIDAS)] == []


def test_sem_arquivo_pesado_fora_das_capturas():
    pesados = []
    for p in _arquivos():
        if p.startswith("docs/capturas/"):
            continue
        caminho = RAIZ / p
        if caminho.is_file() and caminho.stat().st_size > LIMITE:
            pesados.append(f"{p} ({caminho.stat().st_size / 1e6:.1f} MB)")
    assert pesados == []


def test_a_regra_pega_os_casos_do_1105():
    nomes = ["ruff-0.17.5-py3-none-manylinux_2_17_x86_64.whl", "estructo/desenho/template_escritorio.py.orig",
             "x.rej", "estructo/ok.py"]
    assert [p for p in nomes if p.lower().endswith(PROIBIDAS)] == nomes[:3]
