"""IU.LM1: capturas da caixa de layers no edifício de concreto (planta e 3D) e no galpão metálico (3D e nós e barras).

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 2300x1000x24" python tools/bench/capturar_lm1.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.capturar_met20e import galpao
    from tools.exemplo_3d import edificio_exemplo
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        import time
        fim = time.monotonic() + 1.5
        while time.monotonic() < fim:
            app.processEvents()
        w.screen().grabWindow(0).save(os.path.join(saida, f"IU.LM1-{nome}.png"))
        print(nome, flush=True)

    def abrir(projeto, arranjo):
        j = JanelaPrincipal()
        j.resize(1760, 1000)
        j.move(530, 0)
        j.show()
        j.definir_projeto(projeto)
        j.definir_arranjo(arranjo)
        j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
        j.abrir_editor(j.vista_principal.alvo)
        return j

    ed = edificio_exemplo()
    j = abrir(Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]), "Planta e 3D")
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(tipo.id))
    caixa = j.layers.abrir_caixa()
    caixa.resize(520, 620)
    caixa.move(4, 90)
    for p in j._plantas():  # noqa: SLF001
        p.enquadrar()
    foto(j, "1-tudo-ligado")
    j.layers.aplicar("ocultar", ["lajes"])
    j.layers.aplicar("bloquear", ["pilares"])
    caixa.itens["lajes"].setSelected(True)
    foto(j, "2-lajes-ocultas-pilares-bloqueados")
    j.layers._guardar = lambda _x: None  # noqa: SLF001
    j.configuracoes.remove("layers")
    j.hide()
    caixa.hide()
    p, g = galpao()
    m = abrir(p, "Planta e 3D")
    m.abas_centrais.currentWidget().alternar_maximizada("3D")
    for v in m._vistas_3d():  # noqa: SLF001
        v.enquadrar()
    caixa = m.layers.abrir_caixa()
    caixa.resize(520, 700)
    caixa.move(4, 90)
    foto(m, "3-galpao")
    chaves = ["contraventamentos", "tercas", "pilares_metalicos", "vigas_metalicas"]
    m.layers.aplicar("isolar", chaves)
    for c in chaves:
        caixa.itens[c].setSelected(True)
    foto(m, "4-galpao-isolado")
    w = m.abrir_nos_e_barras()
    m.hide()
    caixa.show()
    w.move(530, 0)
    w.resize(1760, 1000)
    w.quadro_3d.enquadrar()
    foto(w, "5-nos-e-barras")
    m.configuracoes.remove("layers")
    os._exit(0)
