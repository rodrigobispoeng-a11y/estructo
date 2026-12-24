"""Trava de medida no notebook (24/12/2026).

As frentes medem tempo e memória da OBRA-7 no notebook do escritório (tools/bench). O job «main: lentos e seriais
após a fila» roda nos mesmos runners (NOTE-RODRIGO-N) depois de cada lote e estragava a medida (14h31 UTC, no meio
dos pilares PG.70–73). Com a trava, a medida avisa que está rodando e os lentos esperam por ela.

- A frente cria a trava antes de medir e apaga ao terminar:
  `py -3.13 tools\\ci\\trava_medida.py --criar "PG.70 pilares"` e `py -3.13 tools\\ci\\trava_medida.py --apagar`.
  De Python: `with trava_medida.travar("PG.70 pilares"): ...`.
- O job dos lentos chama `--esperar` antes dos testes: enquanto houver trava válida, espera; se a main andar nesse
  meio tempo, sai sem rodar (a fila já disparou os lentos da main mais nova, que esperam do mesmo jeito).
- A trava vale no máximo VALIDADE_S (2 h) desde a última gravação: medida que caiu sem apagar não prende o CI.

Arquivo: %PUBLIC%\\estructo-medida.lock (C:\\Users\\Public, gravável por qualquer conta da máquina, inclusive a dos
serviços dos runners), ou o caminho da variável de ambiente ESTRUCTO_TRAVA_MEDIDA. Só biblioteca padrão.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Iterator

VALIDADE_S = 2 * 3600
PAUSA_S = 60


def caminho() -> Path:
    if os.environ.get("ESTRUCTO_TRAVA_MEDIDA"):
        return Path(os.environ["ESTRUCTO_TRAVA_MEDIDA"])
    base = os.environ.get("PUBLIC") or os.environ.get("TMPDIR") or "/tmp"
    return Path(base) / "estructo-medida.lock"


def criar(motivo: str = "", arquivo: Path | None = None) -> Path:
    arq = arquivo or caminho()
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(f"{motivo}\n{time.strftime('%Y-%m-%d %H:%M:%S')}\n", encoding="utf-8")
    return arq


def apagar(arquivo: Path | None = None) -> None:
    (arquivo or caminho()).unlink(missing_ok=True)


@contextlib.contextmanager
def travar(motivo: str = "", arquivo: Path | None = None) -> Iterator[Path]:
    arq = criar(motivo, arquivo)
    try:
        yield arq
    finally:
        apagar(arq)


def valida(arquivo: Path, agora: float | None = None) -> bool:
    """Trava existe e foi gravada há menos de VALIDADE_S."""
    try:
        idade = (time.time() if agora is None else agora) - arquivo.stat().st_mtime
    except FileNotFoundError:
        return False
    return idade < VALIDADE_S


def main_remota() -> str | None:
    """SHA da main no GitHub (None se não deu para ler: aí só a trava decide)."""
    try:
        r = subprocess.run(["git", "ls-remote", "origin", "refs/heads/main"], capture_output=True, text=True,
                           timeout=60, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    partes = r.stdout.split()
    return partes[0] if r.returncode == 0 and partes else None


def esperar(sha: str, arquivo: Path | None = None, main: Callable[[], str | None] = main_remota,
            dormir: Callable[[float], None] = time.sleep, log: Callable[[str], None] = print) -> str:
    """«rodar» quando não há trava válida; «pular» se a main passou de `sha` enquanto esperava."""
    arq = arquivo or caminho()
    avisou = False
    while valida(arq):
        atual = main()
        if atual and sha and atual != sha:
            log(f"main andou para {atual[:12]} durante a medida; os lentos dela rodam no lugar destes")
            return "pular"
        if not avisou:
            log(f"medida em curso no notebook ({arq}): {arq.read_text(encoding='utf-8', errors='replace').strip()}")
            avisou = True
        dormir(PAUSA_S)
    if avisou:
        log("medida terminou (ou a trava venceu); os lentos começam")
    return "rodar"


def principal(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--criar", metavar="MOTIVO", nargs="?", const="")
    g.add_argument("--apagar", action="store_true")
    g.add_argument("--esperar", metavar="SHA")
    a = p.parse_args(argv)
    if a.apagar:
        apagar()
        print(f"trava apagada: {caminho()}")
        return 0
    if a.criar is not None:
        print(f"trava criada: {criar(a.criar)} (vale {VALIDADE_S // 3600} h; apague ao terminar)")
        return 0
    resultado = esperar(a.esperar)
    saida = os.environ.get("GITHUB_OUTPUT")
    if saida:
        with open(saida, "a", encoding="utf-8") as f:
            f.write(f"pular={'1' if resultado == 'pular' else '0'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
