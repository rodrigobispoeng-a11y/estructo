"""Gera a pasta do template de desenho do Tekla no estilo das pranchas metálicas (TK.7).

    python tools/template_tekla.py --ambiente "C:\\ProgramData\\Trimble\\Tekla Structures\\2025.0\\Environments\\Brazil" --destino pasta

O ambiente do Tekla é só lido. A pasta gerada não vai para o repositório: parte dela vem dos arquivos da instalação.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from estructo.tekla.template_desenho import gerar


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ambiente", type=Path, required=True, help="pasta Environments\\Brazil do Tekla")
    p.add_argument("--destino", type=Path, required=True)
    a = p.parse_args()
    try:
        r = gerar(a.ambiente, a.destino)
    except (FileNotFoundError, ValueError) as erro:
        print(erro, file=sys.stderr)
        return 1
    print(f"{len(r.arquivos)} arquivos em {a.destino}")
    for nome, chaves in r.ausentes.items():
        print(f"  {nome}: o arquivo do Tekla não tem {', '.join(chaves)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
