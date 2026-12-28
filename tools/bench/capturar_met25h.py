"""Capturas da MET.25h (força das mesas das vigas nos pilares e chapa de reforço) depois do processamento global: python tools/bench/capturar_met25h.py <pasta>.

As chapas no 3D: QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met25h.py <pasta> 3d"""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def montar():
    """Pilares de alma fina com vigas dos dois lados: sem reforço, com chapas nos dois lados da alma e com um lado só; e um de altura variável com as chapas de borda inclinada."""
    from test_alma_do_pilar_met25f import _limpo, _pilar, _viga
    from test_reforco_da_alma_met25h import IV, VS, _reforcar, _trapezios

    g = _limpo()
    for k, lados in enumerate(((), (1, -1), (1,))):
        x = 6.0 * k
        p = _pilar(g, f"P{k + 1}", x, 0.0, 6.0, VS)
        for nome, s in (("E", -1), ("D", 1)):
            _viga(g, f"V{k + 1}{nome}", (x, 0.0, 3.5), (x + 2.0 * s, 0.0, 3.5), 15.0)
        antes = len(g.e.chapas_metalicas)
        _reforcar(g, p, lados)
        for c in g.e.chapas_metalicas[antes:]:
            c.nome, c.origem = f"{c.nome}-P{k + 1}", (c.origem[0] + x, *c.origem[1:])
    p = _pilar(g, "P4", 18.0, 0.0, 4.0, IV)
    _viga(g, "V4", (18.0, 0.0, 2.0), (20.0, 0.0, 2.0), 100.0)
    _trapezios(g, p)
    return g


def no_3d(pasta: Path) -> None:
    """O pilar de alma fina com as chapas (P2) e o de altura variável com a borda inclinada (P4)."""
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
    for nome, x, z in (("alma-fina", 6.0, 3.5), ("altura-variavel", 18.0, 2.0)):
        for _ in range(2):
            v.cena.enquadrar(caixa=(x - 0.35, -0.2, z - 0.45, x + 0.35, 0.2, z + 0.45))
            v.desenhar()
            for _ in range(30):
                app.processEvents()
                time.sleep(0.01)
        v.screen().grabWindow(v.winId()).save(str(pasta / f"met25h-3d-{nome}.png"))


if __name__ == "__main__":
    if sys.argv[2:] == ["3d"]:
        no_3d(Path(sys.argv[1]))
        sys.exit()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import capturar_met25f
    capturar_met25f.montar = montar
    capturar_met25f.capturar(Path(sys.argv[1]), "met25h")
