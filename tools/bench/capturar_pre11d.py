"""Capturas da PRE.11d: a fôrma da viga em L invertido, com a alça sobre o centro de gravidade, o painel e o memorial do içamento.

Uso: python tools/bench/capturar_pre11d.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PIL import Image  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from test_viga_peca_armadura_pre16c import _edificio, _pecas  # noqa: E402

from estructo.aplicacoes import detalhar, memorias  # noqa: E402
from estructo.aplicacoes import peca_pre_moldada_desenho as pd  # noqa: E402
from estructo.desenho import memorial_pdf, saida_folha  # noqa: E402
from estructo.geometria import secoes_pecas as sp  # noqa: E402
from estructo.modelo import emissao as em  # noqa: E402
from estructo.modelo import pecas_pre_moldadas as pc  # noqa: E402

SEM_DENTE = dict(dente_inicio_c=0.0, dente_inicio_h=0.0, dente_fim_c=0.0, dente_fim_h=0.0)


def png(pdf: Path, saida: Path, dpi: int, pagina: int | None = None) -> None:
    paginas = ["-f", str(pagina), "-l", str(pagina)] if pagina else []
    subprocess.run(["pdftoppm", "-png", "-singlefile", "-r", str(dpi), *paginas, str(pdf), str(saida.with_suffix(""))], check=True)


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janelas import elementos as jel
    from estructo_ui.inspector import Inspector
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    p, e = _edificio((0.0, 8.0), 0.40, 0.60, **SEM_DENTE, secao_peca=sp.L_INVERTIDO, peca_alma=0.15, peca_hi=0.20, peca_mi=0.0)
    (peca,) = _pecas(e)
    saida_folha.exportar_pdf_documento(pd.documento_do_grupo(e, pc.GrupoPecas(peca, [peca]), p.criterios), tmp / "forma.pdf")
    png(tmp / "forma.pdf", pasta / "pre-11d-alcas.png", 200)

    p, e = _edificio((0.0, 14.0), 0.15, 0.60, **SEM_DENTE, alca_ponta=0.90)
    viga = e.pavimentos[1].vigas[0]
    painel = Inspector()
    painel.mostrar(jel.descricao_viga(e), [jel.AtributosViga(viga)], "V1")
    painel.resize(380, 2100)
    painel.show()
    app.processEvents()
    app.processEvents()
    painel.grab().save(str(pasta / "pre-11d-painel.png"))
    grelhas = {}
    _docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    print("\n".join(avisos))
    lista = memorias.memorias_de_vigas(e, {"vigas": grelhas})
    folhas = []
    for nivel in (memorial_pdf.INTERMEDIARIO, memorial_pdf.COMPLETO):
        pdf = tmp / f"{nivel}.pdf"
        memorial_pdf.gerar_pdf(p, e, em.Folha("Memorial de cálculo", em.CONTEUDO_MEMORIAL, "A4"), lista, str(pdf), nivel)
        paginas = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True).stdout.split("\f")
        k = next(n for n, texto in enumerate(paginas, 1) if "Alças e içamento" in texto or "Eixo das alças" in texto)
        png(pdf, tmp / f"{nivel}.png", 110, k)
        folhas.append(Image.open(tmp / f"{nivel}.png"))
    junto = Image.new("RGB", (sum(f.width for f in folhas), max(f.height for f in folhas)), "white")
    x = 0
    for f in folhas:
        junto.paste(f, (x, 0))
        x += f.width
    junto.save(pasta / "pre-11d-memoria.png")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
