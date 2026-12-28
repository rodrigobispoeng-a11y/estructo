"""Capturas da PRE.23q em «Ferros em 3D»: a alça grossa na viga I de alma de 12 cm (barra do meio e estribo da mesa), os ganchos na aba baixa do T
invertido e o último estribo do dente largo. Para o «antes», rodar com a pasta do repositório num worktree da main.

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre23q.py <pasta de saída> [raiz do repositório]
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "xcb" if os.environ.get("DISPLAY") else "offscreen")
RAIZ = Path(sys.argv[2] if len(sys.argv) > 2 else Path(__file__).resolve().parents[2])
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aplicacoes import detalhar  # noqa: E402
from estructo.colisao import colocacao as co  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from estructo_ui.vista3d.armaduras import JanelaArmaduras3D  # noqa: E402
from tests import test_viga_peca_armadura_pre16c as tv  # noqa: E402


def viga(forma, b, h, vao, dente):
    p, e = tv._edificio((0.0, vao), b, h, secao_peca=forma, **({} if dente else {k: 0.0 for k in tv.DENTES}))
    tv._sem_forma(p)
    return detalhar.gerar(p, e, ("vigas",))[0][0]


def casos():
    """(nome, documento, centro, de onde se olha, distância m)."""
    doc = viga("I", 0.35, 0.70, 12.0, False)
    a = doc.aplicacao["modelo_3d"]["alca"]["lugar"]
    yield "barra-do-meio", doc, (a, 0.175, 0.69), (-0.35, -0.12, 1.0), 0.62
    doc = viga("I", 0.40, 0.80, 8.0, True)
    d = doc.aplicacao["modelo_3d"]
    yield "estribo-da-mesa", doc, (d["comprimento"] - d["alca"]["lugar"] + 0.12, 0.20, 0.13), (0.12, -1.0, 0.10), 0.75
    yield "dente-largo", doc, (0.24, 0.20, 0.62), (0.1, -1.0, 0.12), 1.1
    yield "aba-do-t", viga("T invertido", 0.60, 0.60, 8.0, False), (0.0, 0.30, 0.12), (-1.0, -0.02, 0.03), 0.95


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, doc, centro, de, longe in casos():
        c = co.do_documento(doc)
        j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=doc.nome, contatos=c.contatos, pecas=c.pecas)
        j.resize(1500, 950)
        j.show()
        QTest.qWait(2000)
        ren, n = j.vista.renderer.ren, sum(v * v for v in de) ** 0.5
        cam = ren.GetActiveCamera()
        cam.SetFocalPoint(*centro)
        cam.SetPosition(*(p + longe * v / n for p, v in zip(centro, de)))
        cam.SetViewUp(*((1.0, 0.0, 0.0) if de[2] / n > 0.9 else (0.0, 0.0, 1.0)))
        for _ in range(2):
            ren.ResetCameraClippingRange()
            j.vista.desenhar()
            QTest.qWait(1200)
        app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).save(str(pasta / f"{nome}.png"))
        j.hide()
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
