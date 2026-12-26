"""Capturas da PRE.13i: a prancha do consolo com o tirante por baixo do estribo e os nós do pilar com dois e com quatro consolos em «Ferros em 3D».

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre13i.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "xcb" if os.environ.get("DISPLAY") else "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aplicacoes import detalhar  # noqa: E402
from estructo.colisao import colocacao as co  # noqa: E402
from estructo.desenho import saida_folha  # noqa: E402
from estructo.pilares import processamento as pp  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from estructo_ui.vista3d.armaduras import JanelaArmaduras3D  # noqa: E402
from tests.test_consolo_no_pilar_3d_pre13f import _peca  # noqa: E402
from tests.test_consolo_tirante_cruzado_pre13h import canto  # noqa: E402


def _no(app, c, titulo: str, no: tuple, arquivo: Path) -> None:
    """O nó do pilar visto por fora do canto dos consolos."""
    j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=titulo, contatos=c.contatos, pecas=c.pecas)
    j.resize(1500, 950)
    j.show()
    QTest.qWait(1200)
    j.isometrica()
    ren = j.vista.renderer.ren
    cam = ren.GetActiveCamera()
    longe = 2.2                                            # m, do olho ao nó
    cam.SetFocalPoint(*no)
    cam.SetPosition(*(no[k] + longe * u for k, u in enumerate((math.cos(0.9) * 0.9, math.sin(0.9) * 0.9, 0.43))))
    ren.ResetCameraClippingRange()
    j.vista.desenhar()
    QTest.qWait(500)
    app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).save(str(arquivo))
    j.hide()


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = canto()
    docs, _avisos = detalhar.gerar(p, e, ("consolos", "pilares"), pilares=pp.processar(p, e))
    pdf = Path(tempfile.mkdtemp()) / "consolo.pdf"
    saida_folha.exportar_pdf_documento(next(d for d in docs if d.tipo == "armadura_consolo" and d.nome != "C1"), pdf)
    subprocess.run(["pdftoppm", "-png", "-singlefile", "-r", "200", str(pdf), str(pasta / "pre-13i-prancha")], check=True)
    _no(app, co.do_documento(next(d for d in docs if "P1" in d.nome and d.tipo != "armadura_consolo"), pilar=e.pilares[0].id), "P1", (0.12, 0.12, 3.85),
        pasta / "pre-13i-dois.png")
    quatro = _peca(((0, 0.40, 200.0), (180, 0.40, 200.0), (90, 0.40, 200.0, 0.02), (270, 0.40, 200.0, 0.02)))
    _no(app, co.do_documento(quatro), "P1", (0.12, 0.12, 3.85), pasta / "pre-13i-quatro.png")
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
