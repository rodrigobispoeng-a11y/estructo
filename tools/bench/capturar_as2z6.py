"""AS.2z6: os detalhes de fixação das telhas e dos painéis, desenho a desenho. O galpão tem Isotelha na cobertura, com emenda e calha, Trapezoidal 40/980 nas
laterais e Isofachada nos oitões.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_as2z6.py <pasta de saída> [pedaço do nome dos desenhos]
As folhas dele: python tools/bench/capturar_as2z.py <saida.pdf> as2z6"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]


def galpao():
    from capturar_as9a import galpao as base

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import produtos_fechamento as pr
    from tests.test_macros_metalicas_met20d import _por
    p, e = base()
    telha = next(c for c in e.conjuntos_metalicos if c.tipo == cj.COBRIR)
    da_telha = list(telha.base)
    e.conjuntos_metalicos.remove(telha)
    _por(e, cj.COBRIR, base=da_telha, linha=pr.TERMICA, produto="Isotelha trapezoidal 1000", espessura="PIR 30 mm", comprimento=4.0, recobrimento=0.25)
    return p, e


def main(pasta: Path, pedaco: str = "Fixações") -> None:
    from capturar_pre11d import png
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    app = QApplication.instance() or QApplication([])      # noqa: F841 — as fontes
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = galpao()
    nomes = [i.nome for i in md.inventario(md.montar(e, p.criterios)) if pedaco in i.nome]
    for k, d in enumerate(md.documentos(e, p.criterios, md.Escolha(desenhos=frozenset(nomes)))[0]):
        saida_folha.exportar_pdf_documento(d, pasta / f"{k}.pdf")
        png(pasta / f"{k}.pdf", pasta / f"{k}.png", 110)
        print(k, d.nome)


if __name__ == "__main__":
    main(Path(sys.argv[1]), *sys.argv[2:])
