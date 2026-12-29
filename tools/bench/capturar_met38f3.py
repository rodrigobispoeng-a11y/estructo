"""MET.38f3: a prancha do pilar do joelho com a diagonal soldada em penetração total nas pontas. Uso: python tools/bench/capturar_met38f3.py <pasta>"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    from capturar_as7 import folha
    from test_macros_que_faltam_met38f import ligar
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    e, x, ids, h = ligar("joelho-reforco-diagonal")
    folha(h.projeto, e, [ids[0], x.criadas["ED1"]], saida, "A2")
    (saida / "AS.7-6-folha.png").rename(saida / "MET.38f3-1-prancha.png")
    from PIL import Image
    im = Image.open(saida / "MET.38f3-1-prancha.png")
    w, k = im.size
    im.crop((int(0.07 * w), int(0.22 * k), int(0.55 * w), int(0.62 * k))).save(saida / "MET.38f3-2-recorte.png")


if __name__ == "__main__":
    main(sys.argv[1])
