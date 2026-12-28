"""Capturas da PRE.23k: a tela da mesa do painel π na nervura de 20/24, com mesa de 4 e de 6 cm e altura de 40, em «Ferros em 3D».

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre23k.py <pasta de saída>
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

from estructo.aplicacoes import painel_pi_desenho as ppd  # noqa: E402
from estructo.colisao import colocacao as co  # noqa: E402
from estructo.modelo import alveolares as al  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from estructo_ui.vista3d.armaduras import JanelaArmaduras3D  # noqa: E402
from tests.test_laje_pi_edificio_pre23 import com_paineis  # noqa: E402

# vista → (centro, de onde se olha, aproximação)
VISTAS = {"nervura": ((1.1, 0.625, 0.36), (-1.0, -0.9, 0.55), 0.55), "corte": ((0.0, 0.625, 0.36), (-1.0, 0.0, 0.05), 0.40)}


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    for mesa in (0.04, 0.06):
        s = al.secao_pi_por_medidas("P", largura=2.50, altura=0.40, mesa=mesa, entre=1.25, b_baixo=0.20, b_cima=0.24)
        doc = next(d for d in ppd.documentos(com_paineis(s)[1]) if d.nome == "LP2")
        c = co.do_documento(doc)
        j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=f"{doc.nome}, mesa de {mesa * 100:.0f} cm", contatos=c.contatos, pecas=c.pecas)
        j.resize(1500, 950)
        j.show()
        QTest.qWait(2500)
        j.isometrica()
        j.vista.desenhar()
        QTest.qWait(1000)
        for nome, (centro, de, longe) in VISTAS.items():
            ren = j.vista.renderer.ren
            cam = ren.GetActiveCamera()
            n = sum(v * v for v in de) ** 0.5
            cam.SetFocalPoint(*centro)
            cam.SetPosition(*(p + longe * 1.6 * v / n for p, v in zip(centro, de)))
            cam.SetViewUp(0.0, 0.0, 1.0)
            ren.ResetCameraClippingRange()
            j.vista.desenhar()
            QTest.qWait(1500)
            app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).save(str(pasta / f"pre-23k-mesa-{mesa * 100:.0f}-{nome}.png"))
        j.hide()
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
