"""Testes «serial» do CI, um arquivo por processo (27/11/2026).

Os marcados como serial (tests/conftest.py, TESTES_SERIAIS) rodavam todos num processo só. Com o arquivo das capturas
do editor junto, o coletor de lixo do Python apagou objetos Qt que ele deixou no meio de um teste do MCP
(test_mcp_m2b, «Garbage-collecting» dentro de TeclasGlobais.eventFilter durante a miniatura da tela inicial) e o
processo caiu com segfault, derrubando PRs sem relação (#653, #655, #658). Um processo por arquivo: o que um arquivo
deixa não chega ao outro. Nenhum teste deixa de rodar.

Uso: `python tools/ci/serial.py [--processos N] <opções do pytest>` (as mesmas de antes, com o -m que escolhe os
testes). Sai com 0 se nenhum teste foi escolhido (como o «exit 5» do pytest era tratado) e com o pior código entre os
arquivos. Só biblioteca padrão.

`--processos N` (30/12/2026, lentos da main no notebook): N arquivos ao mesmo tempo, cada um no seu processo, a saída
de cada um impressa inteira quando ele termina. Com o xdist, cada processo rodava um terço dos lentos e chegava a 4–5 GB
nos testes de MEF da metálica, sem devolver a memória ao Windows até o fim: as rodadas de 28 a 30/12 caíram com
MemoryError de poucos MiB mesmo com 2 processos. Um processo por arquivo devolve tudo ao terminar o arquivo.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor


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


def separar_processos(argv: list[str]) -> tuple[int, list[str]]:
    """Tira `--processos N` (ou `--processos=N`) dos argumentos; o resto vai ao pytest. Padrão 1."""
    resto: list[str] = []
    n = 1
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--processos" and i + 1 < len(argv):
            n, i = int(argv[i + 1]), i + 2
            continue
        if a.startswith("--processos="):
            n = int(a.split("=", 1)[1])
        else:
            resto.append(a)
        i += 1
    return max(n, 1), resto


def com_basetemp_proprio(argv: list[str], i: int) -> list[str]:
    """O pytest apaga o --basetemp ao começar: com dois processos ao mesmo tempo, cada arquivo ganha uma pasta própria
    dentro dele (`<basetemp>/<i>`)."""
    saida: list[str] = []
    j = 0
    while j < len(argv):
        a = argv[j]
        if a == "--basetemp" and j + 1 < len(argv):
            os.makedirs(argv[j + 1], exist_ok=True)       # o pytest só cria a última pasta
            saida += [a, os.path.join(argv[j + 1], str(i))]
            j += 2
            continue
        if a.startswith("--basetemp="):
            os.makedirs(a.split("=", 1)[1], exist_ok=True)
            a = "--basetemp=" + os.path.join(a.split("=", 1)[1], str(i))
        saida.append(a)
        j += 1
    return saida


def main(argv: list[str]) -> int:
    processos, argv = separar_processos(argv)
    base = [sys.executable, "-m", "pytest"]
    coleta = subprocess.run(base + ["--collect-only", "-q", *argv], capture_output=True, text=True, check=False)
    if coleta.returncode == 5:
        print("nenhum teste serial nesta seleção")
        return 0
    if coleta.returncode != 0:
        print(coleta.stdout, coleta.stderr, sep="\n")
        return coleta.returncode
    arquivos = arquivos_coletados(coleta.stdout)
    if processos == 1:
        pior = 0
        for arq in arquivos:
            print(f"--- {arq} (processo próprio)", flush=True)
            rc = subprocess.run(base + [*argv, arq], check=False).returncode
            if rc not in (0, 5):
                pior = pior or rc
        return pior

    def rodar(item: tuple[int, str]) -> tuple[str, int, str, float]:
        i, arq = item
        t0 = time.monotonic()
        r = subprocess.run(base + com_basetemp_proprio(argv, i) + [arq], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, errors="replace", check=False)
        return arq, r.returncode, r.stdout, time.monotonic() - t0

    pior = 0
    print(f"{len(arquivos)} arquivos, {processos} processos ao mesmo tempo, um processo por arquivo", flush=True)
    with ThreadPoolExecutor(processos) as ex:
        for arq, rc, saida, dt in ex.map(rodar, enumerate(arquivos)):
            print(f"--- {arq} (processo próprio, {dt:.0f} s, código {rc})", flush=True)
            print(saida, end="" if saida.endswith("\n") else "\n", flush=True)
            if rc not in (0, 5):
                pior = pior or rc
    return pior


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
