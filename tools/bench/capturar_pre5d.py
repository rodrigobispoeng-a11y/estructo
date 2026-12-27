"""Capturas da PRE.5d: a planta de um pré-moldado com um consolo em cada encontro, na tela e na folha.

Uso: xvfb-run -a -s "-screen 0 1600x1200x24" python tools/bench/capturar_pre5d.py <pasta de saída> [sufixo]
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtWidgets import QApplication  # noqa: E402
from test_titulos_consolos_pre5d import edificio_de_nove_pilares  # noqa: E402

from estructo_ui.planta import VistaPlanta  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402


def main(pasta: Path, sufixo: str) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app, "claro")
    pasta.mkdir(parents=True, exist_ok=True)
    _p, e = edificio_de_nove_pilares()
    for nome, estado in (("tela", "modelador"), ("folha", "formas")):
        v = VistaPlanta(None)
        v.resize(1500, 1150)
        v.estado_plotagem = estado
        v.show()
        v.carregar(e, e.pavimentos[1].id)
        for _ in range(20):
            app.processEvents()
        v.enquadrar(margem=0.02, caixa=(-1.0, 3.6, 9.4, 11.0))
        for _ in range(40):
            app.processEvents()
        v.grab().save(str(pasta / f"pre-5d-{nome}{sufixo}.png"))


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "")
