"""As figuras da biblioteca de ligações (MET.38): cada modelo de `aplicacoes.catalogo_ligacoes`, montado pela macro dele e desenhado em 3D, com a ordem dos cliques.

xvfb-run -a python tools/figuras_das_ligacoes.py [id ...]          grava em estructo_ui/tema/ligacoes/<id>.png

Rodar de novo quando um modelo ou uma macro mudar de desenho.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from estructo.aplicacoes import catalogo_ligacoes as ct  # noqa: E402
from estructo_ui.vista_trabalho.figura_da_ligacao import desenhar  # noqa: E402

PASTA = RAIZ / "estructo_ui" / "tema" / "ligacoes"


def main(quais) -> None:
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    PASTA.mkdir(parents=True, exist_ok=True)
    for m in ct.MODELOS:
        if not quais or m.id in quais:
            desenhar(m).convertToFormat(QImage.Format.Format_ARGB32).save(str(PASTA / f"{m.id}.png"))


if __name__ == "__main__":
    main(sys.argv[1:])
