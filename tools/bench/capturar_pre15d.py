"""PRE.15d: capturas da fôrma, da armadura e da planta de montagem de duas vigas em L, a segunda girada 180° em relação à primeira.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_pre15d.py <pasta>
"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]

from capturar_pre23 import png

TIPOS = {"peca_pre_moldada": "forma", "viga_peca": "armadura", "montagem_pecas": "planta"}


def main(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import detalhar
    from estructo.desenho import saida_folha
    from tests.test_viga_girada_pre15d import obra
    _app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    pdf = Path(tempfile.mkdtemp()) / "d.pdf"
    docs, avisos = detalhar.gerar(*obra(False), ("vigas", "pecas"))
    print(avisos)
    for doc in docs:
        tipo = doc.aplicacao["tipo"]
        print(tipo, doc.nome)
        if tipo in TIPOS and doc.aplicacao.get("marca") != "FP1":
            saida_folha.exportar_pdf_documento(doc, pdf)
            png(pdf, pasta / f"pre15d-{TIPOS[tipo]}.png", 130)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
