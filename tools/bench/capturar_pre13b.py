"""Capturas da PRE.13b: o pilar com as bainhas da capa, a armadura da capa, o topo com o cintamento e as verificações no memorial.

Uso: python tools/bench/capturar_pre13b.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]

from capturar_pre11d import png  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aplicacoes import detalhar, memorias  # noqa: E402
from estructo.desenho import memorial_pdf, saida_folha  # noqa: E402
from estructo.modelo import elementos as el  # noqa: E402
from estructo.modelo import emissao as em  # noqa: E402
from estructo.pilares import processamento as pp  # noqa: E402
from tests.test_ligacoes_do_pilar_pre13b import _dois_andares  # noqa: E402
from tests.test_pilar_etapas_pre13 import _no_topo  # noqa: E402


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())

    def exportar(doc, nome: str) -> None:
        saida_folha.exportar_pdf_documento(doc, tmp / f"{nome}.pdf")
        png(tmp / f"{nome}.pdf", pasta / f"pre-13b-{nome}.png", 170)
    p, e = _dois_andares()
    docs, avisos = detalhar.gerar(p, e, ("vigas", "pilares"), pilares=pp.processar(p, e))
    print("\n".join(avisos))
    exportar(next(d for d in docs if d.nome == "P2"), "bainhas")
    exportar(next(d for d in docs if d.aplicacao["tipo"] == "viga_capa"), "capa")
    p, e = _no_topo((0.0, 6.0, 12.0), ((0.0, 0.0), (6.0, 0.0), (12.0, 0.0)))
    e.pavimentos[1].vigas[0].cargas.append(el.CargaAplicada("Permanente", 80.0))
    proc, grelhas = pp.processar(p, e), {}
    docs, avisos = detalhar.gerar(p, e, ("pilares",), pilares=proc, grelhas=grelhas)
    print("\n".join(avisos))
    exportar(next(d for d in docs if "P2" in d.nome), "topo")
    lista = memorias.memorias_de_pilares(e, {"pilares": proc, "vigas": grelhas}, ["P2"], p)
    pdf = tmp / "memorial.pdf"
    memorial_pdf.gerar_pdf(p, e, em.Folha("Memorial de cálculo", em.CONTEUDO_MEMORIAL, "A4"), lista, str(pdf), memorial_pdf.COMPLETO)
    import subprocess
    paginas = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True).stdout.split("\f")
    k = next(k for k, texto in enumerate(paginas, 1) if "Cintamento do topo" in texto)
    png(pdf, pasta / "pre-13b-memorial.png", 130, k)
    print(Image.open(pasta / "pre-13b-memorial.png").size)
    app.processEvents()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
