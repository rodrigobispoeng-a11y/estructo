"""Capturas da PRE.13j: a prancha dos consolos opostos com o tirante passante e o nó do pilar com dois e com quatro consolos em «Ferros em 3D».

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/capturar_pre13j.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]

from capturar_pre13i import _no  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aplicacoes import consolos_do_modelo as cm  # noqa: E402
from estructo.colisao import colocacao as co  # noqa: E402
from estructo.desenho import saida_folha  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo  # noqa: E402
from tests.test_consolo_no_pilar_3d_pre13f import _peca  # noqa: E402

OPOSTOS = ((0, 0.40, 200.0), (180, 0.40, 200.0))


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)))
    docs, _avisos = cm.documentos(p, e, {})
    pdf = Path(tempfile.mkdtemp()) / "consolo.pdf"
    saida_folha.exportar_pdf_documento(next(d for d in docs if d.nome == "C2=C3"), pdf)
    subprocess.run(["pdftoppm", "-png", "-singlefile", "-r", "200", str(pdf), str(pasta / "pre-13j-prancha")], check=True)
    _no(app, co.do_documento(_peca(OPOSTOS)), "P1", (0.0, 0.0, 3.85), pasta / "pre-13j-opostos.png")
    _no(app, co.do_documento(_peca((*OPOSTOS, (90, 0.40, 200.0, 0.02), (270, 0.40, 200.0, 0.02)))), "P1", (0.0, 0.0, 3.85), pasta / "pre-13j-quatro.png")
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
