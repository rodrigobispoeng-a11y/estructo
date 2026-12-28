"""Capturas da MET.25i (chapa de topo do pilar e mísula na força das mesas) depois do processamento global: python tools/bench/capturar_met25i.py <pasta>.

As peças no 3D: QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met25i.py <pasta> 3d"""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def montar():
    """Pórtico de 20 m com o joelho lançado pela macro nos dois lados: P1 com mísula, chapa de topo e enrijecedores; P2 com a mísula sem os enrijecedores."""
    from test_joelho_e_cumeeira_as4h import fazer, lgm, portico
    g = portico("W 530 × 66,0", "W 530 × 66,0")
    g.V1.carga_permanente = g.V2.carga_permanente = 6.0
    for p, v, enrijecer in ((g.C1, g.V1, True), (g.C2, g.V2, False)):
        fazer(g, lgm.JOELHO, p, v, uniao=lgm.SOLDADA, misula=lgm.MISULA_EMBAIXO, enrijecer=enrijecer)
    return g


def no_3d(pasta: Path) -> None:
    import time

    from PySide6.QtWidgets import QApplication

    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    v = Vista3D()
    v.cena.carregar(montar().e)
    v.resize(1300, 900)
    v.show()
    for _ in range(2):
        v.cena.enquadrar(caixa=(-0.3, 49.7, 5.0, 1.2, 50.3, 6.5))
        v.desenhar()
        for _ in range(30):
            app.processEvents()
            time.sleep(0.01)
    v.screen().grabWindow(v.winId()).save(str(pasta / "met25i-3d.png"))


if __name__ == "__main__":
    Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
    if sys.argv[2:] == ["3d"]:
        no_3d(Path(sys.argv[1]))
        sys.exit()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import capturar_met25f
    capturar_met25f.montar = montar
    capturar_met25f.capturar(Path(sys.argv[1]), "met25i")
