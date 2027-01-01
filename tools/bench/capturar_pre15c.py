"""PRE.15c: captura do relatório «Peças pré-moldadas» com os nomes na montagem.

    PYTHONPATH=<raiz>:<raiz>/tests:<raiz>/tools/bench QT_QPA_PLATFORM=offscreen python tools/bench/capturar_pre15c.py <saída.png>
"""
import sys

from PySide6.QtWidgets import QApplication, QTextBrowser
from test_viga_peca_armadura_pre16c import _edificio

from estructo import relatorios_resultados as rr
from estructo.aplicacoes import detalhar
from estructo.modelo import elementos as el


def main(saida: str) -> None:
    app = QApplication([])
    p, e = _edificio((0.0, 5.99, 11.98))
    e.pavimentos[1].vigas[0].cargas.append(el.CargaAplicada("Permanente", 15.0, trecho=(6.3, 11.6)))
    e.documentos, _avisos = detalhar.gerar(p, e, ("vigas",))
    tela = QTextBrowser()
    tela.setHtml(rr.pagina("pecas", rr.Contexto(e, None, projeto=p)))
    tela.resize(1200, 900)
    tela.show()
    app.processEvents()
    tela.resize(1200, min(int(tela.document().size().height()) + 10, 1600))
    app.processEvents()
    tela.grab().save(saida)


if __name__ == "__main__":
    main(sys.argv[1])
