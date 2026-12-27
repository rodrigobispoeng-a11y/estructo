"""Memória do processo do pytest antes e depois de cada teste (27/12/2026), para achar o teste que a acumula.

    MEMORIA_POR_TESTE=/tmp/memoria.tsv PYTHONPATH=.:tools/bench python -m pytest -p memoria_por_teste -o addopts="" tests/test_x.py

Um processo só (sem `-n`). Cada linha do arquivo: MB antes, MB depois e o teste; ao fim, imprime o pico e os dez que mais somaram."""
import os

import psutil
import pytest

PROCESSO = psutil.Process()
LINHAS: list[tuple[int, int, str]] = []


def mb() -> int:
    return round(PROCESSO.memory_info().rss / 2**20)


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    antes = mb()
    r = yield
    LINHAS.append((antes, mb(), item.nodeid))
    return r


def pytest_terminal_summary(terminalreporter):
    if not LINHAS:
        return
    if arquivo := os.environ.get("MEMORIA_POR_TESTE"):
        with open(arquivo, "w", encoding="utf-8") as f:
            f.writelines(f"{a}\t{d}\t{n}\n" for a, d, n in LINHAS)
    terminalreporter.write_line(f"memória: {LINHAS[0][0]} MB no começo, {LINHAS[-1][1]} MB no fim, {max(d for _, d, _ in LINHAS)} MB no maior fim de teste")
    for a, d, n in sorted(LINHAS, key=lambda x: x[0] - x[1])[:10]:
        terminalreporter.write_line(f"  {d - a:+5d} MB  {n}")
