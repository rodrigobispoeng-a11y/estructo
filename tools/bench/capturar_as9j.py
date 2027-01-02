"""AS.9j e AS.9k: as folhas da laje de steel deck em PDF, sobre o mezanino da AS.9g, com um balanço de 1,2 m.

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
    for c in ed.conjuntos_metalicos:
        if c.nome.startswith("PN"):
            c.pontos = [(13.2 if x > 12 else x, *r) for x, *r in c.pontos]
    nomes = frozenset(i.nome for i in md.inventario(md.montar(ed, projeto.criterios)) if "steel deck" in i.nome)
    for d in md.documentos(ed, projeto.criterios, md.Escolha(desenhos=nomes))[0]:
        if "steel deck" in d.nome:
            nome = os.path.join(saida, f"AS.9j-{d.nome.replace(' ', '-')}.pdf")
            saida_folha.exportar_pdf_documento(d, nome)
            print(nome)
