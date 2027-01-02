"""IFC.1: capturas de «Montar edifício do IFC»: a prévia, a planta com o 3D de cada pavimento pedido e o edifício inteiro, de frente e por trás.

QT_SCALE_FACTOR=2 QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 3600x2100x24" python tools/bench/capturar_ifc1.py <arquivo.ifc> <pasta de saída> [índice do pavimento]...

O arquivo de obra e as capturas dele não entram no repositório."""
import os
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import montar_ifc
    from estructo_ui.principal import edificio_do_ifc
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    arquivo, saida, indices = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3:]]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(Projeto())
    rotulo = os.path.splitext(os.path.basename(arquivo))[0]

    def girar(segundos=1.0):
        fim = time.time() + segundos
        while time.time() < fim:
            app.processEvents()

    def foto(w, nome):
        girar()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"IFC1-{rotulo}-{nome}.png"))

    def conferir(janela, nome_arquivo, resultado, usados):
        d = montar_ifc.JanelaMontarIFC(nome_arquivo, resultado, usados, janela)
        d.show()
        foto(d, "previa")
        d.close()
        return "Edifício do IFC"
    edificio_do_ifc.conferir = conferir
    t = time.time()
    assert edificio_do_ifc.importar(j, arquivo), j.statusBar().currentMessage()
    print("montado em", round(time.time() - t, 1), "s:", j.statusBar().currentMessage()[:400])
    ed = j.projeto.edificios[-1]
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    planta = j.abas_centrais.currentWidget().plantas["Planta"]
    girar(3)
    (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    v3.definir_modo("edificio")
    for k in indices or range(len(ed.pavimentos)):
        j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(ed.pavimentos[k].id))
        divisor.setSizes([800, 600])
        girar(3)
        planta.enquadrar()
        v3.enquadrar(None)
        foto(j, f"pav{k}")
    v3.orientar((-1, 1, 1))                      # por trás, de onde se veem os muros
    foto(j, "atras")
    sys.stdout.flush()
    os._exit(0)                                  # sem a pergunta de salvar o projeto
