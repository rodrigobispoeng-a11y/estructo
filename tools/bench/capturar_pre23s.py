"""Capturas da PRE.23s em «Ferros em 3D» das vigas pré-moldadas em L e T invertidos: os ganchos na ponta e a segunda camada junto do estribo da aba. Para o
«antes», rodar com a pasta do repositório num worktree da main.

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre23s.py <pasta de saída> [raiz do repositório]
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
from tests import test_viga_capa_negativa_pre11b as tc  # noqa: E402
from tests import test_viga_peca_armadura_pre16c as tv  # noqa: E402


def com_capa(forma, b, h, vao, carga):
    p, e = tc._engastada(q=carga, f=0.0, xs=(0.0, vao, 2 * vao), secao_peca=forma)
    for v in e.pavimentos[1].vigas:
        v.b, v.h = b, h
    tv._sem_forma(p)
    return next(d for d in detalhar.gerar(p, e, ("vigas",))[0] if d.aplicacao["tipo"] == "viga_peca")


def casos():
    """(nome, documento, centro, de onde se olha, distância m)."""
    doc = com_capa("L invertido", 0.40, 0.60, 9.0, 30.0)
    yield "l-ponta", doc, (0.10, 0.20, 0.15), (-1.0, -0.55, 0.45), 1.05
    yield "l-segunda-camada", doc, (0.75, 0.16, 0.08), (-1.0, -0.45, 0.35), 0.75
    yield "t-ponta", com_capa("T invertido", 0.50, 0.70, 9.0, 30.0), (0.10, 0.25, 0.15), (-1.0, 0.45, 0.45), 1.10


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
        cam.SetViewUp(0.0, 0.0, 1.0)
        for _ in range(2):
            ren.ResetCameraClippingRange()
            j.vista.desenhar()
            QTest.qWait(1200)
        app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).save(str(pasta / f"{nome}.png"))
        j.hide()
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
