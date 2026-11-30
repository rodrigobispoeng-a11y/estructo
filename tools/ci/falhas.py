"""Só os arquivos de teste que falharam num lote vermelho (escopo «falhas» do CI, 30/11/2026).

A fila (tools/ci/fila.py) monta o ramo fila/falhas-N com a main + um PR só do lote e dispara este escopo com os arquivos
que falharam no lote (entrada «testes», separados por vírgula). Roda esses arquivos como no CI do PR: os não seriais
em paralelo e os seriais um arquivo por processo, nunca os lentos (o lote também não os roda). Verde = o PR não quebra
esses testes sozinho com a main e volta ao próximo lote.

Uso: `python tools/ci/falhas.py <opções do pytest>` com a variável TESTES; PYTEST_N processos (padrão 4). Arquivo que
não existe na árvore (teste novo de outro PR do lote) fica de fora. Sai com 0 se nada sobrou para rodar e com o pior
código entre as rodadas. Só biblioteca padrão.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def arquivos_pedidos(texto: str, raiz: Path = Path(".")) -> list[str]:
    """Arquivos da entrada «testes» que existem nesta árvore, sem repetição, na ordem."""
    vistos: list[str] = []
    for parte in texto.replace("\n", ",").split(","):
        arq = parte.strip().replace("\\", "/")
        if arq and arq.endswith(".py") and ".." not in arq and (raiz / arq).is_file() and arq not in vistos:
            vistos.append(arq)
    return vistos


def main(argv: list[str]) -> int:
    arquivos = arquivos_pedidos(os.environ.get("TESTES", ""))
    if not arquivos:
        print("nenhum dos arquivos pedidos existe nesta árvore; nada a rodar")
        return 0
    print(f"{len(arquivos)} arquivo(s): {', '.join(arquivos)}", flush=True)
    base = [sys.executable, "-m", "pytest", *argv]
    n = os.environ.get("PYTEST_N") or "4"
    rodadas = [base + ["-n", n, "--dist", "worksteal", "-m", "not lento and not serial", *arquivos]]
    rodadas += [base + ["-m", "serial and not lento", arq] for arq in arquivos]
    pior = 0
    for cmd in rodadas:
        rc = subprocess.run(cmd).returncode
        if rc not in (0, 5):                     # 5 = nada escolhido (arquivo sem serial, por exemplo)
            pior = pior or rc
    return pior


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
