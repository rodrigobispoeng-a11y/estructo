"""AS.9b: a prancha de telhamento em PDF, no galpão da AS.9a.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_as9b.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_telhamento as mt
    from estructo.desenho import saida_folha
    from tools.bench.capturar_as9a import galpao
    app = QApplication([])
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    projeto, ed = galpao()
    for d in md.documentos(ed, projeto.criterios)[0]:
        if d.nome.startswith((mt.COBERTURA, mt.PAREDE, mt.CORTES, mt.RECORTADAS, mt.LISTA)):
            nome = os.path.join(saida, f"AS.9b-{d.nome.replace(' ', '-')}.pdf")
            saida_folha.exportar_pdf_documento(d, nome)
            print(nome)
