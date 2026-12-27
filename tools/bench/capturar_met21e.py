"""MET.21e: capturas da aba Vento (cobertura e paredes) e do relatório «Perfis de aço» do galpão de exemplo.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1200x24" python tools/bench/capturar_met21e.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from capturar_met21b import galpao
    from PySide6.QtWidgets import QApplication, QScrollArea, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.analitico import cargas, combinacoes, portico, vento
    from estructo_ui.janelas.edificio import JanelaEdificio
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    projeto, ed = galpao()
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(40):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"MET21e-{nome}.png"))
    d = JanelaEdificio(ed, projeto=projeto)
    d.resize(1500, 1100)
    d.show()
    aba = next(k for k in range(d.abas.count()) if d.abas.tabText(k) == "Vento")
    d.abas.setCurrentIndex(aba)
    for _ in range(40):
        app.processEvents()
    for area in d.abas.widget(aba).findChildren(QScrollArea):
        area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
    foto(d, "aba-vento")
    d.hide()
    snap, _avisos = vento.acoes_horizontais(projeto, ed, cargas.carregar_portico(projeto, ed, portico.gerar(projeto, ed)))
    r = verificacao_edificio.verificar(projeto, ed, (snap, combinacoes.resolver_casos(snap)))
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1150)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 1150)
    janela.show()
    t.setHtml(relatorio.pagina(ctx))
    t.show()
    foto(janela, "relatorio-perfis")
    t.verticalScrollBar().setValue(t.verticalScrollBar().maximum())
    foto(janela, "relatorio-vento")
    terca = next(b for b in ed.barras_metalicas if b.funcao == "Terça")
    t.setHtml(relatorio.pagina_do_elemento(ctx, terca.id))
    foto(janela, "terca-de-borda")
    sys.stdout.flush()
    os._exit(0)
