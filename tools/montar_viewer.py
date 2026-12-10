"""Monta `estructo/bim/viewer/viewer.html` a partir dos arquivos de origem em `estructo/bim/viewer/fonte/`.

Revisão do código, item V1 (10/12/2026): o viewer era um HTML de ~800 linhas editado à mão, com CSS, marcação e o
JavaScript de todas as partes (abas, pranchas, WebGL, medidas, ficha…) num arquivo só. Agora cada parte tem o seu
arquivo, numerado na ordem em que entra; o `viewer.html` é a simples concatenação deles, byte a byte (o teste
`tests/test_viewer_fonte_v1.py` confere). O programa continua lendo o `viewer.html` montado, que segue no repositório.

Uso:
    python tools/montar_viewer.py            # grava o viewer.html
    python tools/montar_viewer.py --conferir # só confere; código 1 se o viewer.html não bate com a fonte
"""

from __future__ import annotations

import sys
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1] / "estructo" / "bim" / "viewer"
FONTE = PASTA / "fonte"
SAIDA = PASTA / "viewer.html"


def partes() -> list[Path]:
    """Os arquivos de origem, na ordem do número do nome (00-, 01-, …)."""
    return sorted(p for p in FONTE.iterdir() if p.is_file() and p.suffix in (".html", ".css", ".js"))


def montar() -> str:
    return "".join(p.read_text(encoding="utf-8") for p in partes())


def main(argv: list[str]) -> int:
    texto = montar()
    if "--conferir" in argv:
        atual = SAIDA.read_text(encoding="utf-8")
        if atual != texto:
            print("viewer.html difere da fonte: rode python tools/montar_viewer.py")
            return 1
        print("viewer.html confere com a fonte")
        return 0
    SAIDA.write_bytes(texto.encode("utf-8"))
    print(f"gravado {SAIDA} ({len(partes())} partes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
