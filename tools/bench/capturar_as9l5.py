"""AS.9l5: as folhas da laje de steel deck com as barras ao longo das vigas mistas, sobre os pilares, em PDF.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_as9l5.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    from tests.test_barras_viga_mista_as9l5 import piso
    app = QApplication([])
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    projeto, ed = piso()
    for d in md.documentos(ed, projeto.criterios)[0]:
        if "steel deck" in d.nome:
            nome = os.path.join(saida, f"AS.9l5-{d.nome.replace(' ', '-')}.pdf")
            saida_folha.exportar_pdf_documento(d, nome)
            print(nome)
