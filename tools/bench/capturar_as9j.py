"""AS.9j: a planta e os cortes da laje de steel deck em PDF, sobre o mezanino da AS.9g.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_as9j.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    from tools.bench.capturar_as9g import piso
    app = QApplication([])
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    projeto, ed = piso()
    for d in md.documentos(ed, projeto.criterios)[0]:
        if "steel deck" in d.nome:
            nome = os.path.join(saida, f"AS.9j-{d.nome.replace(' ', '-')}.pdf")
            saida_folha.exportar_pdf_documento(d, nome)
            print(nome)
