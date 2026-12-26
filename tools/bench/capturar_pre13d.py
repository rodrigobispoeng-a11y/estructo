"""Capturas da PRE.13d: a armadura e as bainhas do pilar pré-moldado em «Ferros em 3D», a peça inteira e o nó da viga.

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre13d.py <pasta de saída>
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
from estructo.colisao import colocacao as co  # noqa: E402
from estructo.pilares import processamento as pp  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from estructo_ui.vista3d.armaduras import JanelaArmaduras3D  # noqa: E402
from tests.test_ligacoes_do_pilar_pre13b import _dois_andares  # noqa: E402


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = _dois_andares()
    docs, _avisos = detalhar.gerar(p, e, ("vigas", "pilares"), grelhas={}, pilares=pp.processar(p, e))
    doc = next(d for d in docs if d.nome == "P2")
    c = co.do_documento(doc)
    j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=doc.nome, contatos=c.contatos, pecas=c.pecas)
    j.resize(1500, 950)
    j.show()
    QTest.qWait(1500)
    j.isometrica()

    def foto(nome: str, centro=None, dolly: float = 1.0) -> None:
        ren = j.vista.renderer.ren
        cam = ren.GetActiveCamera()
        if centro is not None:
            atual, olho = cam.GetFocalPoint(), cam.GetPosition()
            cam.SetFocalPoint(*centro)
            cam.SetPosition(*(centro[k] + olho[k] - atual[k] for k in range(3)))
        cam.Dolly(dolly)
        ren.ResetCameraClippingRange()
        j.vista.desenhar()
        QTest.qWait(700)
        app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).save(str(pasta / f"pre-13d-{nome}.png"))
    foto("pilar")
    foto("bainhas", (0.0, 0.0, 4.56), 6.0)
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
