"""Capturas da PRE.23r em «Ferros em 3D» da viga I pré-moldada: as caudas dos estribos das duas mesas na alma baixa, a segunda camada sob a diagonal do
estribo da mesa, a barra emendada na ponta da mesa e a alça sob a diagonal. Para o «antes», rodar com a pasta do repositório num worktree da main.

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre23r.py <pasta de saída> [raiz do repositório]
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


def com_capa(b, h, vao, engaste, carga):
    p, e = tc._engastada(q=carga, f=engaste, xs=(0.0, vao, 2 * vao), secao_peca="I")
    for v in e.pavimentos[1].vigas:
        v.b, v.h = b, h
    return _peca(p, e)


def sem_capa(b, h, vao):
    return _peca(*tv._edificio((0.0, vao), b, h, secao_peca="I", **{k: 0.0 for k in tv.DENTES}))


def _peca(p, e):
    tv._sem_forma(p)
    return next(d for d in detalhar.gerar(p, e, ("vigas",))[0] if d.aplicacao["tipo"] == "viga_peca")


def casos():
    """(nome, documento, centro, de onde se olha, distância m)."""
    doc = com_capa(0.30, 0.50, 6.0, 0.0, 15.0)
    m = doc.aplicacao["modelo_3d"]["mesas"][0]
    x = m["s0"] + (m["s1"] - m["s0"]) / m["quantidade"] * 9.5
    yield "caudas-das-mesas", doc, (x, 0.15, 0.25), (-0.75, -1.0, 0.12), 0.60
    doc = com_capa(0.30, 0.60, 9.0, 0.0, 30.0)
    m = doc.aplicacao["modelo_3d"]["mesas"][1]
    x = m["s0"] + (m["s1"] - m["s0"]) / m["quantidade"] * 9.5
    yield "segunda-camada", doc, (x, 0.262, 0.078), (-0.75, 1.0, 0.25), 0.22
    yield "barra-emendada", sem_capa(0.50, 0.90, 12.5), (3.221, 0.466, 0.072), (-0.55, 1.0, 0.30), 0.22
    doc = com_capa(0.30, 0.60, 9.0, 1.0, 20.0)
    yield "alca-na-mesa", doc, (1.86, 0.16, 0.125), (0.35, -1.0, 0.15), 0.40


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
