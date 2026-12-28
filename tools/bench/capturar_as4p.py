"""AS.4p: o vento na cobertura em arco na aba Vento e no relatório da metálica, com a tesoura de banzo curvo da macro.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as4p.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication, QScrollArea, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janelas.edificio import JanelaEdificio
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_macros_metalicas_met20d import _galpao, _por, _superiores, _tesoura
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    projeto, ed = _galpao()
    t = _tesoura(ed, contorno=cj.ARCO_CURVO)
    for tipo in (cj.TERCAS, cj.COBERTURA):
        _por(ed, tipo, base=_superiores(t))
    ed.vento.v0 = 40.0
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(40):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.4p-{nome}.png"))
    d = JanelaEdificio(ed, projeto=projeto)
    d.resize(1500, 1000)
    d.show()
    aba = next(k for k in range(d.abas.count()) if d.abas.tabText(k) == "Vento")
    d.abas.setCurrentIndex(aba)
    for _ in range(40):
        app.processEvents()
    for area in d.abas.widget(aba).findChildren(QScrollArea):
        area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
    foto(d, "aba-vento")
    d.hide()
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    print(*r.avisos, sep="\n")
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1050)
    n = NavegadorRelatorios(janela)
    n.resize(1300, 1050)
    janela.show()
    n.show()
    n.setHtml(relatorio.pagina(ctx))
    n.scrollToAnchor("")
    n.find("Cobertura em arco")
    n.verticalScrollBar().setValue(n.verticalScrollBar().value() + n.cursorRect().top() - 120)
    foto(janela, "relatorio")
    sys.stdout.flush()
    os._exit(0)
