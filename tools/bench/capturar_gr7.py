"""GR.7: captura do desenho da grelha com uma laje num piso auxiliar (caso do K.9a2 com a laje LX de 4 × 3 m no piso 1
e uma laje L1 de 4 × 2 m no piso do pavimento), para o lado a lado com o editor do TQS.

capturar_gr7.py <pasta de saída>   (janela real: xvfb-run, QT_QPA_PLATFORM=xcb)"""
import os
import sys

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path[:0] = [raiz, os.path.join(raiz, "tests")]
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    from test_nivel_auxiliar_k9a2 import _caso

    from estructo.modelo import elementos as el
    from estructo_ui.janelas.desenho_grelha import JanelaDesenhoGrelha
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    try:
        aplicar_tema(app)
    except TypeError:
        pass
    proj, ed, tipo = _caso()
    tipo.lajes.append(el.Laje("LX", id="LX", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)],
                              espessura=0.12, nivel_auxiliar=1))
    j = JanelaDesenhoGrelha(proj, ed, tipo.id, f"{ed.nome} › {tipo.nome} (laje LX no piso auxiliar 1)")
    j.resize(1600, 900)
    j.show()
    from PySide6.QtGui import QCursor
    QCursor.setPos(1900, 1070)
    for _ in range(20):
        app.processEvents()
    j.vista.enquadrar()
    for _ in range(10):
        app.processEvents()
    j.grab().save(os.path.join(saida, "GR7-estructo-piso-auxiliar.png"))
    print("ok", saida)
