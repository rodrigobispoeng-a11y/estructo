"""PRE.23v: capturas da planta «Armadura do diafragma» de um piso em L e de um em T, sem capa. Uso: python tools/bench/capturar_pre23v.py <pasta>"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]

from capturar_pre23 import png  # noqa: E402
from test_canto_da_cinta_pre23v import FORMAS, piso_de_blocos, planta_em_l  # noqa: E402


def main(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import diafragma_desenho as dgd
    from estructo.desenho import saida_folha
    from estructo.lajes import diafragma_pre as dg
    app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    pdf = Path(tempfile.mkdtemp()) / "d.pdf"
    em_t = piso_de_blocos(FORMAS["T"])
    casos = {f"planta-{x:.0f}": planta_em_l(x) for x in (90.0, 0.0)} | {"piso-em-t": (*em_t, dg.verificar(*em_t[:2]))}
    for nome, (projeto, e, pav, lista) in casos.items():
        for v in pav.vigas:
            v.capa_h, v.capa_b, v.capa_alma_h, v.capa_alma_b = 0.05, 0.40, 0.20, 0.20
        (doc,), avisos = dgd.documentos(projeto, e, lista)
        print("\n".join(avisos))
        saida_folha.exportar_pdf_documento(doc, pdf)
        png(pdf, pasta / f"pre-23v-{nome}.png", 170)
    del app


if __name__ == "__main__":
    main(Path(sys.argv[1]))
