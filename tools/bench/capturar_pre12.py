"""Capturas da PRE.12: a calculadora de dente Gerber (elevação, 3D e ferros em 3D) e o detalhe em prancha.

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre12.py <pasta de saída> (precisa do pdftoppm; sem o xvfb, os ferros em 3D saem em branco)
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "xcb" if os.environ.get("DISPLAY") else "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]

from capturar_pre11d import png  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.desenho import saida_folha  # noqa: E402
from estructo_ui.janelas.calculadora_dente import CalculadoraDente  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    j = CalculadoraDente()
    j.resize(1560, 1100)
    j.show()
    app.processEvents()
    j.grab().save(str(pasta / "pre-12-calculadora.png"))
    j.croqui.resize(620, 440)
    j.croqui.grab().save(str(pasta / "pre-12-elevacao.png"))
    v = j.abrir_3d()
    v.resize(1500, 950)

    def espera() -> None:
        for _ in range(30):
            app.processEvents()
            time.sleep(0.02)
    espera()
    v.cor.setCurrentIndex(v.cor.findData("funcao"))
    v.vista.renderer.ren.ResetCamera()
    v.vista.renderer.ren.GetActiveCamera().Dolly(1.1)
    v.vista.renderer.ren.ResetCameraClippingRange()
    espera()
    v.screen().grabWindow(v.winId()).save(str(pasta / "pre-12-ferros-3d.png"))
    # de perto: os ganchos e a defasagem dos estribos do dente
    ren, d = v.vista.renderer.ren, j.resultado.dados
    camera = ren.GetActiveCamera()
    camera.SetFocalPoint(0.12, 0.0, d.h - 0.06)
    camera.SetPosition(-0.55, -0.55, d.h + 0.50)
    camera.SetViewUp(0.0, 0.0, 1.0)
    ren.ResetCameraClippingRange()
    ren.GetRenderWindow().Render()
    espera()
    v.screen().grabWindow(v.winId()).save(str(pasta / "pre-12-ganchos.png"))
    print(len(v.sessao.itens), "avisos no 3D")
    v.close()
    (doc,) = j.documentos_do_detalhe()
    pdf = Path(tempfile.mkdtemp()) / "d.pdf"
    saida_folha.exportar_pdf_documento(doc, pdf)
    png(pdf, pasta / "pre-12-prancha.png", 170)
    app.processEvents()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
