"""Capturas da PRE.13: a prancha do pilar com as zonas de estribos dos consolos e do cálice, e a seção da peça no memorial.

Uso: python tools/bench/capturar_pre13.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]

from capturar_pre11d import png  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from test_consolo_global_p12e1c2 import pre_moldado_continuo  # noqa: E402

from estructo.aplicacoes import memorias  # noqa: E402
from estructo.aplicacoes import peca_pre_moldada_armadura as pa  # noqa: E402
from estructo.desenho import memorial_pdf, saida_folha  # noqa: E402
from estructo.modelo import emissao as em  # noqa: E402
from estructo.pilares import processamento as pp  # noqa: E402


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)), repeticoes=2)
    proc = pp.processar(p, e)
    docs, avisos, _feitos = pa.documentos(e, proc.esforcos, p.criterios)
    print("\n".join(avisos))
    saida_folha.exportar_pdf_documento(next(d for d in docs if "P2" in d.nome), tmp / "armadura.pdf")
    png(tmp / "armadura.pdf", pasta / "pre-13-pilar.png", 200)
    lista = memorias.memorias_de_pilares(e, {"pilares": proc}, ["P2"], p)
    folhas = []
    for nivel in (memorial_pdf.INTERMEDIARIO, memorial_pdf.COMPLETO):
        pdf = tmp / f"{nivel}.pdf"
        memorial_pdf.gerar_pdf(p, e, em.Folha("Memorial de cálculo", em.CONTEUDO_MEMORIAL, "A4"), lista, str(pdf), nivel)
        paginas = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True).stdout.split("\f")
        for k, texto in enumerate(paginas, 1):
            if "rmadura única" in texto:
                png(pdf, tmp / f"{nivel}.png", 110, k)
                folhas.append(Image.open(tmp / f"{nivel}.png"))
    junto = Image.new("RGB", (sum(f.width for f in folhas), max(f.height for f in folhas)), "white")
    x = 0
    for f in folhas:
        junto.paste(f, (x, 0))
        x += f.width
    junto.save(pasta / "pre-13-memorial.png")
    app.processEvents()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
