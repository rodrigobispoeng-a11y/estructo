"""PRE.23w: capturas da planta «Armadura do diafragma» de pisos com capa em parte das lajes. Uso: python tools/bench/capturar_pre23w.py <pasta>"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]

from capturar_pre23 import png  # noqa: E402
from test_piso_misto_pre23w import EM_L, misto  # noqa: E402


def main(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import diafragma_desenho as dgd
    from estructo.desenho import saida_folha
    app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    pdf = Path(tempfile.mkdtemp()) / "d.pdf"
    casos = {"retangular": misto(capas=(0.05, 0.0, 0.0), angulo=0.0), "em-l": misto(EM_L, (0.0, 0.05, 0.0, 0.05)), "tela-a-mais": misto(vento=1.5)}
    for nome, (projeto, e, pav, lista) in casos.items():
        for v in pav.vigas:
            v.capa_h, v.capa_b, v.capa_alma_h, v.capa_alma_b = 0.05, 0.40, 0.20, 0.20
        (doc,), avisos = dgd.documentos(projeto, e, lista)
        print("\n".join(avisos))
        saida_folha.exportar_pdf_documento(doc, pdf)
        png(pdf, pasta / f"pre-23w-{nome}.png", 170)
    del app


if __name__ == "__main__":
    main(Path(sys.argv[1]))
