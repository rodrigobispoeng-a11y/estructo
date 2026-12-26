"""Capturas da PRE.13f: a armadura dos consolos junto da do pilar pré-moldado em «Ferros em 3D», o pilar e o nó.

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre13f.py <pasta de saída>
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "xcb" if os.environ.get("DISPLAY") else "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.colisao import colocacao as co  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from estructo_ui.vista3d.armaduras import JanelaArmaduras3D  # noqa: E402
from estructo.aplicacoes import detalhar  # noqa: E402
from estructo.pilares import processamento as pp  # noqa: E402
from tests import test_consolo_no_pilar_3d_pre13f as t  # noqa: E402
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo  # noqa: E402



def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)), repeticoes=2)
    docs, _avisos = detalhar.gerar(p, e, ("pilares",), pilares=pp.processar(p, e))
    casos = {"dois-lados": (next(d for d in docs if d.nome == "P2"), (0.0, 0.0, 3.75)),
             "canto": (t._peca(((0, 0.40, 200.0), (90, 0.40, 200.0))), (0.1, 0.1, 3.75))}
    for nome, (doc, no) in casos.items():
        c = co.do_documento(doc)
        j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=doc.nome, contatos=c.contatos, pecas=c.pecas)
        j.resize(1500, 950)
        j.show()
        QTest.qWait(1200)
        j.isometrica()
        for vista, centro, dolly in (("pilar", None, 1.0), ("no", no, 6.0)):
            ren = j.vista.renderer.ren
            cam = ren.GetActiveCamera()
            if centro is not None:
                atual, olho = cam.GetFocalPoint(), cam.GetPosition()
                cam.SetFocalPoint(*centro)
                cam.SetPosition(*(centro[k] + olho[k] - atual[k] for k in range(3)))
            cam.Dolly(dolly)
            ren.ResetCameraClippingRange()
            j.vista.desenhar()
            QTest.qWait(500)
            app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).save(str(pasta / f"pre-13f-{nome}-{vista}.png"))
        j.hide()
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
