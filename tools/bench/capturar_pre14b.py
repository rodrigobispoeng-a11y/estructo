"""Capturas da PRE.14b: o cálice no 3D (inteiro e cortado), na planta de fundações, no corte do edifício e no IFC.

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre14b.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "xcb" if os.environ.get("DISPLAY") else "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]

from capturar_pre11d import png  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from test_calice_modelo_pre14 import galpao  # noqa: E402

from estructo.bim import exportar_ifc  # noqa: E402
from estructo.desenho import cortes_edificio, saida_folha  # noqa: E402
from estructo.modelo import CortePlanta  # noqa: E402
from estructo_ui.planta import VistaPlanta  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from estructo_ui.vista3d.janela import JanelaVista3D  # noqa: E402


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    p, e = galpao()
    e.pavimentos[0].sapatas[1].altura_borda = 0.30          # P3: sapata chanfrada
    exportar_ifc.exportar_edificio(e, pasta / "pre-14b.ifc", p)

    corte = CortePlanta("A", (-1.5, 0.0), (17.5, 0.0), "edificio")
    e.cortes.append(corte)
    saida_folha.exportar_pdf_documento(cortes_edificio.documento(e, corte, 50), tmp / "corte.pdf")
    png(tmp / "corte.pdf", pasta / "pre-14b-corte.png", 170)

    v = VistaPlanta(None)
    v.resize(1500, 620)
    v.show()
    v.carregar(e, e.pavimentos[0].id)
    QTest.qWait(300)
    v.enquadrar(margem=0.02, caixa=(5.0, -1.8, 18.0, 1.8))
    QTest.qWait(500)
    v.grab().save(str(pasta / "pre-14b-planta.png"))
    v.close()

    j = JanelaVista3D(e)
    j.resize(1568, 900)
    j.show()
    QTest.qWait(1200)
    vista = j.vista

    def foto(nome: str, centro, dolly: float) -> None:
        cam = vista.renderer.ren.GetActiveCamera()
        atual, olho = cam.GetFocalPoint(), cam.GetPosition()
        cam.SetFocalPoint(*centro)
        cam.SetPosition(*(centro[k] + olho[k] - atual[k] for k in range(3)))
        cam.Dolly(dolly)
        vista.renderer.ren.ResetCameraClippingRange()
        vista.desenhar_agora()
        QTest.qWait(400)
        app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).save(str(pasta / f"pre-14b-{nome}.png"))
    j.vista_padrao(None)
    foto("3d", (12.0, 0.0, -0.4), 3.2)
    c = vista.cena.caixa()
    vista.ajustar_caixa_corte((c[0] - 0.5, 0.0, c[2] - 0.5), (c[3] + 0.5, c[4] + 0.5, c[5] + 0.5))
    j.vista_padrao(None)
    foto("3d-cortado", (12.0, 0.0, -0.4), 3.2)
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
