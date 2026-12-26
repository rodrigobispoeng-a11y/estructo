"""Só alguns arquivos de teste, como no CI do PR (30/11/2026): os que falharam num lote vermelho (escopo «falhas») ou
os afetados pelo PR (pré-teste, tools/ci/afetados.py).

A fila (tools/ci/fila.py) monta o ramo fila/falhas-N com a main + um PR só do lote e dispara este escopo com os arquivos
que falharam no lote (entrada «testes», separados por vírgula). Roda esses arquivos como no CI do PR: os não seriais
em paralelo e os seriais um arquivo por processo, nunca os lentos (o lote também não os roda). Verde = o PR não quebra
esses testes sozinho com a main e volta ao próximo lote.

Uso: `python tools/ci/falhas.py <opções do pytest>` com a variável TESTES (ou --lista arquivo, um por linha; a pasta
`tests` = a suíte inteira); PYTEST_N processos (padrão 4). Arquivo que
não existe na árvore (teste novo de outro PR do lote) fica de fora. Sai com 0 se nada sobrou para rodar e com o pior
código entre as rodadas. Só biblioteca padrão.

Com CI_PARTE="i/N" (pré-teste dividido em partes), a divisão é por ARQUIVO, aqui (26/12/2026): cada parte recebe só os
seus arquivos e os processos do pytest rodam sem CI_PARTE. Antes cada processo (os do xdist e a coleta dos seriais)
coletava a lista inteira e o conftest descartava o que não era da parte: com 2.082 arquivos afetados, a coleta levava
de 8 a 14 min por rodada (#2383, parte 1 cortada no limite de 90 min).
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
        ok = (arq.endswith(".py") and (raiz / arq).is_file()) or (arq == "tests" and (raiz / arq).is_dir())
        if arq and ok and ".." not in arq and arq not in vistos:
            vistos.append(arq)
    return vistos


def _arquivos_de_teste(arquivos: list[str], raiz: Path) -> list[str]:
    """A pasta `tests` vira os arquivos test_*.py dela (o padrão de coleta do pytest)."""
    saida: list[str] = []
    for arq in arquivos:
        if arq == "tests":
            saida += sorted(c.relative_to(raiz).as_posix() for c in (raiz / "tests").rglob("test_*.py"))
        else:
            saida.append(arq)
    return list(dict.fromkeys(saida))


def arquivos_da_parte(arquivos: list[str], i: int, n: int, raiz: Path = Path(".")) -> list[str]:
    """Os arquivos da parte i (1 a n): o maior arquivo vai para a parte menos carregada até aqui (tamanho em bytes como
    medida do tempo; empate pelo nome e pela parte de menor número, a mesma conta em toda máquina)."""
    todos = _arquivos_de_teste(arquivos, raiz)
    if n <= 1:
        return todos
    carga = [0] * n
    dono: dict[str, int] = {}
    for arq in sorted(todos, key=lambda a: (-(raiz / a).stat().st_size, a)):
        k = min(range(n), key=lambda j: (carga[j], j))
        dono[arq] = k
        carga[k] += (raiz / arq).stat().st_size
    return [a for a in todos if dono[a] == i - 1]


def main(argv: list[str]) -> int:
    texto = os.environ.get("TESTES", "")
    if argv[:1] == ["--lista"]:
        texto, argv = Path(argv[1]).read_text(encoding="utf-8"), argv[2:]
    arquivos = arquivos_pedidos(texto)
    if not arquivos:
        print("nenhum dos arquivos pedidos existe nesta árvore; nada a rodar")
        return 0
    env = None
    parte = os.environ.get("CI_PARTE", "").strip()
    if parte:
        i, n = (int(x) for x in parte.split("/"))
        arquivos = arquivos_da_parte(arquivos, i, n)
        env = {k: v for k, v in os.environ.items() if k != "CI_PARTE"}
        if not arquivos:
            print(f"parte {parte}: nenhum arquivo; nada a rodar")
            return 0
        print(f"parte {parte} por arquivo", flush=True)
    print(f"{len(arquivos)} arquivo(s): {', '.join(arquivos)}", flush=True)
    base = [sys.executable, "-m", "pytest", *argv]
    n = os.environ.get("PYTEST_N") or "4"
    pior = 0
    rc = subprocess.run(base + ["-n", n, "--dist", "worksteal", "-m", "not lento and not serial", *arquivos],
                        env=env).returncode
    if rc not in (0, 5):                         # 5 = nada escolhido
        pior = rc
    # seriais: um arquivo por processo (tools/ci/serial.py), só os que têm teste serial
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from serial import arquivos_coletados
    coleta = subprocess.run(base + ["--collect-only", "-q", "-m", "serial and not lento", *arquivos],
                            capture_output=True, text=True, env=env)
    if coleta.returncode not in (0, 5):
        print(coleta.stdout, coleta.stderr, sep="\n")
        return pior or coleta.returncode
    for arq in arquivos_coletados(coleta.stdout) if coleta.returncode == 0 else []:
        print(f"--- {arq} (processo próprio)", flush=True)
        rc = subprocess.run(base + ["-m", "serial and not lento", arq], env=env).returncode
        if rc not in (0, 5):
            pior = pior or rc
    return pior


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
