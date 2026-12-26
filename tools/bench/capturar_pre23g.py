"""Capturas da PRE.23g: a alça de içamento na prancha e em «Ferros em 3D» da viga e do pilar pré-moldados.

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre23g.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "xcb" if os.environ.get("DISPLAY") else "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aplicacoes import detalhar  # noqa: E402
from estructo.aplicacoes import peca_pre_moldada_armadura as pa  # noqa: E402
from estructo.aplicacoes import pilares_do_modelo as pm  # noqa: E402
from estructo.colisao import colocacao as co  # noqa: E402
from estructo.desenho import saida_folha  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from estructo_ui.vista3d.armaduras import JanelaArmaduras3D  # noqa: E402
from tests import test_peca_armadura_pre16b as tp  # noqa: E402
from tests import test_viga_peca_armadura_pre16c as tv  # noqa: E402


def documentos():
    """(nome, documento, onde olhar, de que lado) da viga 20 × 70 e do pilar 40 × 40."""
    p, e = tv._edificio()
    viga = detalhar.gerar(p, e, ("vigas",))[0][0]
    p, e = tp._edificio(altura=6.0)
    pilar = pa.documentos(e, pm.dimensionar(p, e)[1])[0][0]
    x, z = (d.aplicacao["modelo_3d"]["alca"]["lugar"] for d in (viga, pilar))
    return ("viga", viga, (x, 0.10, 0.45), (-0.9, -1.5, 0.7)), ("pilar", pilar, (0.0, -0.10, z), (1.3, -1.4, 0.6))


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, doc, centro, olho in documentos():
        pdf = Path(tempfile.mkdtemp()) / "a.pdf"
        saida_folha.exportar_pdf_documento(doc, pdf)
        subprocess.run(["pdftoppm", "-png", "-singlefile", "-r", "200", str(pdf), str(pasta / f"pre-23g-{nome}-prancha")], check=True)
        c = co.do_documento(doc)
        j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=doc.nome, contatos=c.contatos, pecas=c.pecas)
        j.resize(1500, 950)
        j.show()
        QTest.qWait(1200)
        j.isometrica()
        ren = j.vista.renderer.ren
        cam = ren.GetActiveCamera()
        cam.SetFocalPoint(*centro)
        cam.SetPosition(*(centro[k] + 1.6 * olho[k] for k in range(3)))
        ren.ResetCameraClippingRange()
        j.vista.desenhar()
        QTest.qWait(500)
        app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).save(str(pasta / f"pre-23g-{nome}-3d.png"))
        j.hide()
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
