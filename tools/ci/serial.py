"""Testes «serial» do CI, um arquivo por processo (27/11/2026).

Os marcados como serial (tests/conftest.py, TESTES_SERIAIS) rodavam todos num processo só. Com o arquivo das capturas
do editor junto, o coletor de lixo do Python apagou objetos Qt que ele deixou no meio de um teste do MCP
(test_mcp_m2b, «Garbage-collecting» dentro de TeclasGlobais.eventFilter durante a miniatura da tela inicial) e o
processo caiu com segfault, derrubando PRs sem relação (#653, #655, #658). Um processo por arquivo: o que um arquivo
deixa não chega ao outro. Nenhum teste deixa de rodar.

Uso: `python tools/ci/serial.py <opções do pytest>` (as mesmas de antes, com o -m que escolhe os seriais). Sai com 0 se
nenhum teste foi escolhido (como o «exit 5» do pytest era tratado) e com o pior código entre os arquivos.
Só biblioteca padrão.
"""
from __future__ import annotations

import subprocess
import sys


def arquivos_coletados(saida: str) -> list[str]:
    """Arquivos de teste na saída de `pytest --collect-only -q`, na ordem."""
    vistos: list[str] = []
    for linha in saida.splitlines():
        linha = linha.strip()
        if "::" in linha:                                  # -q: um teste por linha
            arq = linha.split("::", 1)[0]
        elif ": " in linha and linha.rsplit(": ", 1)[1].isdigit():
            arq = linha.rsplit(": ", 1)[0]                 # -qq: «arquivo.py: N»
        else:
            continue
        if arq.endswith(".py") and arq not in vistos:
            vistos.append(arq)
    return vistos


def main(argv: list[str]) -> int:
    base = [sys.executable, "-m", "pytest"]
    coleta = subprocess.run(base + ["--collect-only", "-q", *argv], capture_output=True, text=True)
    if coleta.returncode == 5:
        print("nenhum teste serial nesta seleção")
        return 0
    if coleta.returncode != 0:
        print(coleta.stdout, coleta.stderr, sep="\n")
        return coleta.returncode
    pior = 0
    for arq in arquivos_coletados(coleta.stdout):
        print(f"--- {arq} (processo próprio)", flush=True)
        rc = subprocess.run(base + [*argv, arq]).returncode
        if rc not in (0, 5):
            pior = pior or rc
    return pior


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
