"""MET.21c2: capturas do vento na cobertura (aba Vento do edifício metálico) e das cargas nas terças.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met21c2.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from capturar_met21b import galpao
    from PySide6.QtWidgets import QApplication, QScrollArea

    from estructo_ui.janelas.edificio import JanelaEdificio
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    projeto, ed = galpao()
    app = QApplication([])
    aplicar_tema(app)
    d = JanelaEdificio(ed, projeto=projeto)
    d.resize(1500, 940)
    d.show()
    aba = next(k for k in range(d.abas.count()) if d.abas.tabText(k) == "Vento")
    d.abas.setCurrentIndex(aba)
    for _ in range(40):
        app.processEvents()
    for area in d.abas.widget(aba).findChildren(QScrollArea):
        area.ensureWidgetVisible(d.vento_cobertura, 0, 500)
        area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
    for _ in range(40):
        app.processEvents()
    d.screen().grabWindow(d.winId()).save(os.path.join(saida, "MET21c2-vento-cobertura.png"))
    os._exit(0)
