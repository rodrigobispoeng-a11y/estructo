"""MET.21c1: captura do campo «Trabalha: só à tração» na barra e do resultado do X no galpão com vento.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met21c1.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from capturar_met21b import galpao
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import barras_metalicas as bm
    from estructo.processamento import ESFORCOS_E_ARMADURAS, METALICAS
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    projeto, ed = galpao()
    ed.vento.v0 = 45.0
    xs = [b for b in ed.barras_metalicas if b.funcao in bm.PASSAM]
    ed.barras_metalicas = xs + [b for b in ed.barras_metalicas if b.funcao == "Viga de cobertura"]
    for b in xs:
        b.so_tracao = True
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(projeto)

    def girar(n=30):
        for _ in range(n):
            app.processEvents()

    def fechar_andamento():
        a = getattr(j, "janela_andamento", None)
        if a is not None and a.resultado is not None:
            a.accept()
    relogio = QTimer()
    relogio.timeout.connect(fechar_andamento)
    relogio.start(200)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    girar(60)
    j.processar_global((*ESFORCOS_E_ARMADURAS, METALICAS), "Processamento global", ed)
    girar()
    for w in app.topLevelWidgets():
        if w is not j and w.isVisible() and w.windowTitle():
            w.hide()
    (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    divisor.setSizes([300, 1100])
    v3.definir_modo("edificio")
    j.abas_centrais.currentWidget().plantas["Planta"].botao_mapa.click()
    j._selecionar_do_3d([xs[0].id])
    girar(60)
    v3.enquadrar(None)
    girar()
    from PySide6.QtWidgets import QScrollArea
    for area in j.findChildren(QScrollArea):
        if area.isVisible() and area.verticalScrollBar().maximum() > 0:
            area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
    girar()
    j.screen().grabWindow(j.winId()).save(os.path.join(saida, "MET21c1-diagonal-so-tracao.png"))
    os._exit(0)
