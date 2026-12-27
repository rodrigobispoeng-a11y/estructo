"""Capturas da PRE.23h e da PRE.23p em «Ferros em 3D»: a ponta da viga I de alma de 12 cm sem trecho maciço e a alça de içamento na nervura
12/18 do painel π com três barras de cima (sem as telas, que a cobririam; `antes` usa só a folga de 2 mm).

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre23h.py <pasta de saída>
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

from estructo.aplicacoes import detalhar  # noqa: E402
from estructo.aplicacoes import painel_pi_desenho as ppd  # noqa: E402
from estructo.colisao import alca_3d as a3  # noqa: E402
from estructo.colisao import colocacao as co  # noqa: E402
from estructo.modelo import alveolares as al  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from estructo_ui.vista3d.armaduras import JanelaArmaduras3D  # noqa: E402
from tests import test_viga_peca_armadura_pre16c as tv  # noqa: E402
from tests.test_laje_pi_edificio_pre23 import com_paineis  # noqa: E402


def documentos():
    """(nome, documento, {vista: (centro, de onde se olha, distância m)})."""
    p, e = tv._edificio((0.0, 8.0), 0.40, 0.80, secao_peca="I", **{k: 0.0 for k in tv.DENTES})
    yield "viga-i", detalhar.gerar(p, e, ("vigas",))[0][0], {"ponta": ((0.45, 0.20, 0.38), (-1.0, -1.1, 0.45), 2.3), "corte": ((0.0, 0.20, 0.40), (-1.0, 0.0, 0.0), 1.9)}
    s = al.secao_pi_por_medidas("P", largura=2.50, altura=0.50, mesa=0.05, entre=1.25, b_baixo=0.12, b_cima=0.18)
    doc = next(d for d in ppd.documentos(com_paineis(s)[1]) if d.nome == "LP2")
    x, y = doc.aplicacao["modelo_3d"]["alca"]["lugar"], doc.aplicacao["modelo_3d"]["eixos"][0]
    vistas = {"alca": ((x, y, 0.42), (-0.9, -0.35, 0.8), 0.62), "cima": ((x, y, 0.46), (-0.02, 0.0, 1.0), 0.50)}
    folgas = a3.APERTADAS
    a3.APERTADAS = (a3.FOLGA,)
    yield "alca-pi-antes", doc, vistas
    a3.APERTADAS = folgas
    yield "alca-pi", doc, vistas


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, doc, vistas in documentos():
        c = co.do_documento(doc)
        j = JanelaArmaduras3D([b for b in c.barras if not b.id.startswith("TELA")], c.hospedeiros, titulo=doc.nome, contatos=c.contatos, pecas=c.pecas)
        j.resize(1500, 950)
        j.show()
        QTest.qWait(2500)
        j.isometrica()
        j.vista.desenhar()
        QTest.qWait(1000)
        ren = j.vista.renderer.ren
        for vista, (centro, de, longe) in vistas.items():
            cam, n = ren.GetActiveCamera(), sum(v * v for v in de) ** 0.5
            cam.SetFocalPoint(*centro)
            cam.SetPosition(*(p + longe * v / n for p, v in zip(centro, de)))
            cam.SetViewUp(*((1.0, 0.0, 0.0) if de[2] / n > 0.95 else (0.0, 0.0, 1.0)))
            ren.ResetCameraClippingRange()
            j.vista.desenhar()
            QTest.qWait(1500)
            j.vista.desenhar()
            QTest.qWait(1500)
            app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).save(str(pasta / f"pre-23h-{nome}-{vista}.png"))
        j.hide()
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
