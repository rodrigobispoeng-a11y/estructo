"""MET.21g e MET.21h: capturas da lista de perfis aberta pelo «Aproveitamento» do cartão, e do grupo de terças, no galpão do `capturar_met21b.py`.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met21g.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox

    from estructo.processamento import ESFORCOS_E_ARMADURAS, METALICAS
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.capturar_met21b import galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    projeto, ed = galpao()
    j.definir_projeto(projeto)

    def girar(n=30):
        for _ in range(n):
            app.processEvents()

    def foto(nome):
        girar()
        j.screen().grabWindow(0).save(os.path.join(saida, f"MET.21g-{nome}.png"))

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
    planta = j.abas_centrais.currentWidget().plantas["Planta"]
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(ed.pavimentos[2].id))
    girar(60)
    j.processar_global((*ESFORCOS_E_ARMADURAS, METALICAS), "Processamento global", ed)
    girar()
    for w in app.topLevelWidgets():
        if w is not j and w.isVisible() and w.isWindow() and w.windowTitle():
            w.hide()
    planta.botao_mapa.click()

    def na_pergunta():
        foto("pergunta")
        caixa = next(w for w in app.topLevelWidgets() if isinstance(w, QMessageBox) and w.isVisible())
        next(b for b in caixa.buttons() if b.text() == "Substituir").click()

    def na_lista():
        foto("lista" if not feito else f"lista-{feito[-1]}")
        jan = j.janela_perfis
        if feito:
            jan.reject()
            return
        QTimer.singleShot(400, na_pergunta)
        jan.escolher(next(x.perfil for x in jan.lista if x.passa))
    feito = []
    for nome, ident in (("viga", ed.pavimentos[2].vigas[3].id), ("terca", ed.barras_metalicas[6].id)):
        j._selecionar_do_3d([ident])
        girar()
        QTimer.singleShot(3000, na_lista)
        j.inspector.cartao.abrirPerfis.emit(ident)
        if not feito:
            foto("trocado")
        feito.append("terca")
    tercas = [b.id for b in ed.barras_metalicas if b.funcao == "Terça"]      # MET.21h: o grupo
    j._selecionar_do_3d(tercas)
    j.agrupar_perfis()
    j._selecionar_do_3d(tercas[:1])
    for _ in range(3):
        girar()
    foto("grupo")
    QTimer.singleShot(3000, lambda: (foto("grupo-lista"), j.janela_perfis.reject()))
    j.inspector.cartao.abrirPerfis.emit(tercas[0])
    relogio.stop()
    sys.stdout.flush()
    os._exit(0)
