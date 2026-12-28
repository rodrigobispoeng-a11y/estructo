"""Capturas da PRE.13e: a armadura da viga pré-moldada por peça em «Ferros em 3D», a peça inteira e a ponta.

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre13e.py <pasta de saída>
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
from estructo.desenho import documento as dd  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from estructo_ui.vista3d.armaduras import JanelaArmaduras3D  # noqa: E402
from tests import test_viga_pre_3d_pre13e as t  # noqa: E402

CASOS = {"dente": ("suspensão ø10", (0.30, 0.15, 0.35)), "t-invertido": ("T invertido", (0.35, 0.30, 0.25)), "i": ("I", (0.40, 0.20, 0.40))}


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, (caso, ponta) in CASOS.items():
        doc = dd.DocumentoDesenho(tipo="armadura_viga", nome="V1", escala=50, niveis=[], objetos=[])
        doc.aplicacao = {"tipo": "viga_peca", "modelo_3d": t._modelo(t.CASOS[caso]())}
        c = co.do_documento(doc)
        j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=doc.nome, contatos=c.contatos, pecas=c.pecas)
        j.resize(1500, 950)
        j.show()
        QTest.qWait(1200)
        j.isometrica()
        for vista, centro, dolly in (("peca", None, 1.0), ("ponta", ponta, 6.0)):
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
            app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).save(str(pasta / f"pre-13e-{nome}-{vista}.png"))
        j.hide()
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
