"""Capturas da PRE.14: a calculadora de cálice (corte, 3D e ferros em 3D) e as pranchas do cálice em sapata e em bloco.

Uso: xvfb-run -a python tools/bench/capturar_pre14.py <pasta de saída> (precisa do pdftoppm; sem o xvfb, os ferros em 3D saem em branco)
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
from test_calice_modelo_pre14 import galpao  # noqa: E402

from estructo.aplicacoes import calices_do_modelo  # noqa: E402
from estructo.concreto import calice as ca  # noqa: E402
from estructo.desenho import saida_folha  # noqa: E402
from estructo_ui.janelas.calculadora_calice import CalculadoraCalice  # noqa: E402
from estructo_ui.janelas.esquema_3d import Esquema3D  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    j = CalculadoraCalice()
    j.resize(1500, 1150)
    j.show()
    app.processEvents()
    j.grab().save(str(pasta / "pre-14-calculadora.png"))
    j.croqui.resize(620, 480)
    j.croqui.grab().save(str(pasta / "pre-14-corte.png"))
    j.base.definir_valor(True)
    for campo, valor in ((j.hy, 60), (j.lemb, 120), (j.altura, 100), (j.lado_x, 200), (j.lado_y, 220), (j.s_estacas, 120)):
        campo.setValue(valor)
    j.interface.definir_valor(ca.RUGOSA)
    j.calcular()
    q = j.findChild(Esquema3D)
    q.resize(620, 480)
    q.grab().save(str(pasta / "pre-14-esquema-3d.png"))
    v = j.abrir_3d()
    v.resize(1500, 950)

    def espera() -> None:
        for _ in range(30):
            app.processEvents()
            time.sleep(0.02)
    espera()
    v.cor.setCurrentIndex(v.cor.findData("funcao"))
    v.isometrica()
    v.vista.renderer.ren.GetActiveCamera().Dolly(0.86)
    v.vista.renderer.ren.ResetCameraClippingRange()
    espera()
    v.screen().grabWindow(v.winId()).save(str(pasta / "pre-14-ferros-3d.png"))
    print(len(v.sessao.itens), "avisos no 3D")
    v.close()
    p, e = galpao()
    e.pilares[1].calice_interface = ca.RUGOSA
    e.pavimentos[0].sapatas[1].altura_borda = 0.30          # P3: sapata chanfrada
    docs, avisos = calices_do_modelo.documentos(p, e)
    print("\n".join(avisos))
    for d in docs:
        saida_folha.exportar_pdf_documento(d, tmp / "c.pdf")
        png(tmp / "c.pdf", pasta / f"pre-14-prancha-{d.nome.replace('=', '-')}.png", 170)
    app.processEvents()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
