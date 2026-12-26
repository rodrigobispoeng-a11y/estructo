"""Capturas da PRE.13m a 13o: painel π, capa da viga e detalhe do consolo em «Ferros em 3D».

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre13m.py <pasta de saída>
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

from estructo.aplicacoes import consolos_do_modelo as cm, detalhar, painel_pi_desenho as ppd  # noqa: E402
from estructo.colisao import colocacao as co  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from estructo_ui.vista3d.armaduras import JanelaArmaduras3D  # noqa: E402
from tests import test_consolo_detalhe_3d_pre13o as tc, test_laje_pi_edificio_pre23 as tp, test_viga_capa_negativa_pre11b as tv  # noqa: E402


def _documentos() -> dict:
    """nome da captura → (documento, {vista: (centro, aproximação)})."""
    _p, e, _pav = tp.com_paineis()
    painel = next(d for d in ppd.documentos(e) if d.nome == "LP2")
    capa = tv._capas(detalhar.gerar(*tv._engastada(), ("vigas",))[0])[0]
    consolos = {d.nome: d for d in cm.documentos(*tc.pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, tc.DOIS_VAOS), {})[0]}
    return {"painel-pi": (painel, {"peca": (None, 1.0), "ponta": ((0.5, 0.625, 0.35), 5.0), "alca": ((1.3, 0.625, 0.5), 1.0), "conector": ((0.42, 0.1, 0.58), 1.3)}),
            "capa": (capa, {"peca": (None, 1.0), "apoio": ((5.78, 0.15, 0.55), 6.0)}),
            "consolo": (consolos["C1=C4"], {"peca": (None, 1.0)}), "consolos-opostos": (consolos["C2=C3"], {"peca": (None, 1.0)})}


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, (doc, vistas) in _documentos().items():
        c = co.do_documento(doc)
        j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=doc.nome, contatos=c.contatos, pecas=c.pecas)
        j.resize(1500, 950)
        j.show()
        QTest.qWait(1200)
        j.isometrica()
        for vista, (centro, dolly) in vistas.items():
            ren = j.vista.renderer.ren
            cam = ren.GetActiveCamera()
            if centro is not None:
                atual, olho = cam.GetFocalPoint(), cam.GetPosition()
                cam.SetFocalPoint(*centro)
                cam.SetPosition(*(centro[k] + olho[k] - atual[k] for k in range(3)))
            cam.Dolly(dolly)
            ren.ResetCameraClippingRange()
            j.vista.desenhar()
            QTest.qWait(500)
            app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).save(str(pasta / f"pre-13m-{nome}-{vista}.png"))
        j.hide()
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
