"""Novidades do Estructo (changelog) a partir da história da main: uma linha por atualização publicada, com o número
do PR, agrupadas por dia. A mesma lista aparece em Arquivo › Sobre o Estructo.

Uso: python tools/novidades.py              (últimas 60 atualizações)
     python tools/novidades.py --desde 0.1.672
     python tools/novidades.py --limite 200 > NOVIDADES.md
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from estructo import versao


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--limite", type=int, default=60)
    args.add_argument("--desde", default=None, help="número de versão (ex.: 0.1.672): só as posteriores")
    a = args.parse_args()
    atual = versao.atual()
    print(f"# Estructo {atual.numero} ({atual.data_curta})\n")
    print(versao.novidades_markdown(versao.novidades(a.limite, a.desde)))


if __name__ == "__main__":
    main()
