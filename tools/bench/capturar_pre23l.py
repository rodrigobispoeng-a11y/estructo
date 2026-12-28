"""Capturas da PRE.23l: a planta do diafragma da laje em pedaços e o relatório, com a cobertura em alveolar sem capa.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_pre23l.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_pre23 import png  # noqa: E402
from capturar_pre23j import montar  # noqa: E402

from estructo.lajes import diafragma_pre as dg  # noqa: E402
from estructo.modelo import alveolares as al  # noqa: E402
from estructo.modelo.comandos import Historico  # noqa: E402


def main(pasta: Path) -> None:
    from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import diafragma_desenho as dgd
    from estructo.desenho import saida_folha
    from estructo.relatorio_pecas import pagina
    app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = montar(parede=0.80)
    _fund, piso, cob = e.pavimentos
    del piso.lajes[1]                                       # o vão do meio sem laje
    secao = al.secao_por_medidas("LA20", 1.20, 0.20, 6, 0.15, 0.15)
    Historico(p).executar(al.distribuir_nas_lajes(e, [x.id for x in cob.lajes], secao, 0.05, 90.0, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.18)))
    for x in cob.lajes:
        x.nervura.capa = 0.0
    lista = dg.verificar(p, e)
    docs, avisos = dgd.documentos(p, e, lista)
    print("\n".join([*(f"{d.nome} {d.direcao}: {dg.situacao(d)} {dg.da_viga(d)}" for d in lista), *avisos]))
    tmp = Path(tempfile.mkdtemp())
    for doc in docs:
        saida_folha.exportar_pdf_documento(doc, tmp / "d.pdf")
        png(tmp / "d.pdf", pasta / "pre-23l-planta.png", 170)
    html = pagina(SimpleNamespace(edificio=e, projeto=p, criterios=p.criterios, resultado=SimpleNamespace(lajes={}, diafragmas=lista)))
    texto = QTextDocument()
    texto.setHtml(html[:html.index("<h2>")] + html[html.index("<h2>Vento no diafragma"):].split("<h2>Total")[0])
    pdf = QPdfWriter(str(tmp / "r.pdf"))
    pdf.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    pdf.setPageOrientation(QPageLayout.Orientation.Landscape)
    texto.print_(pdf)
    del pdf
    png(tmp / "r.pdf", pasta / "pre-23l-relatorio.png", 170)
    del app


if __name__ == "__main__":
    main(Path(sys.argv[1]))
