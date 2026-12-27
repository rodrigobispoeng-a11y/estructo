"""IU.TM3: capturas da cota digitada na planta e das alças nas pontas no galpão metálico, e o tempo de cada movimento com a ponta na mão.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_tm3.py <pasta de saída>"""
import os
import statistics
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtCore import QPointF, QSettings
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import Obra, Projeto
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    from tools.bench.capturar_met20e import galpao
    from tools.exemplo_3d import edificio_exemplo
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    ini = os.path.join(saida, "tm3.ini")

    def foto(w, nome):
        fim = time.monotonic() + 1.2
        while time.monotonic() < fim:
            app.processEvents()
        w.screen().grabWindow(0, w.x(), w.y(), w.width(), w.height()).save(os.path.join(saida, f"IU.TM3-{nome}.png"))
        print(nome, flush=True)

    ed = edificio_exemplo()
    j = JanelaPrincipal(QSettings(ini, QSettings.Format.IniFormat))
    j.resize(1760, 1000)
    j.move(0, 0)
    j.show()
    j.definir_projeto(Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]))
    j.definir_arranjo("Planta e 3D")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(tipo.id))
    planta = j._planta_de_trabalho()  # noqa: SLF001
    planta.enquadrar()
    v2 = next(x for x in tipo.vigas if x.nome == "V2")
    j._selecionar_do_3d(frozenset({v2.id}))  # noqa: SLF001
    foto(j, "1-cota-na-planta")
    planta.cota_direta.botao.click()
    planta.cota_direta.campo.setText("1600")
    foto(j, "2-digitando")
    planta.cota_direta.aplicar()
    foto(j, "3-viga-com-16-m")
    j.hide()
    p, g = galpao()
    m = JanelaPrincipal(QSettings(ini, QSettings.Format.IniFormat))
    m.definir_projeto(p)
    m.selecionar_na_arvore(m.nos["Edifícios"].child(0).data())
    w = m.abrir_nos_e_barras()
    w.move(0, 0)
    w.resize(1760, 1000)
    w.usar(qd.SELECIONAR)
    q = w.quadro_3d
    q.enquadrar()
    solta = next((b for b in g.barras_metalicas if cj.da_barra(g, b.id) is None), None)
    if solta is None:                                    # tudo no galpão é de macro: uma barra solta entre dois pilares
        w.usar(qd.BARRA)
        a, b = ((x.x, x.y, 2.0) for x in g.pilares[:2])
        w.lancar(a, (b[0], b[1], 4.5))
        w.usar(qd.SELECIONAR)
        solta = g.barras_metalicas[-1]
        w.recarregar()
    w.definir_selecao({solta.id})
    foto(w, "4-alcas-no-3d")
    q.pegar_alca(1)
    alvo = q._t(max((n.ponto for n in q.conteudo.nos), key=lambda c: (c[2] < 5, c[0], c[1])))  # noqa: SLF001
    tempos = []
    for k in range(40):                                  # o cursor vai da ponta até o nó, com o desenho a cada passo
        de = q._t(q.origem_da_alca)  # noqa: SLF001
        t = time.perf_counter()
        q.apontar(QPointF(de + (alvo - de) * (k / 39)))
        q.repaint()
        tempos.append((time.perf_counter() - t) * 1000)
    print(f"ponta na mão, por movimento: mediana {statistics.median(tempos):.1f} ms, máximo {max(tempos):.1f} ms", flush=True)
    foto(w, "5-ponta-na-mao")
    w._esc()  # noqa: SLF001
    os.remove(ini)
    os._exit(0)
