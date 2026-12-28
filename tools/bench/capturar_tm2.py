"""IU.TM2: capturas de Dividir, Ajustar ponta, Cortar e Copiar para pavimentos, no edifício de concreto e no galpão metálico, e o
tempo de cada comando no modelo (sem a tela), no edifício dado ou no de exemplo.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_tm2.py <pasta de saída> [obra.estructo]"""
import os
import statistics
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtCore import QPointF, QSettings
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import Obra, Projeto, arquivo
    from estructo.modelo import edicao_especial as ee
    from estructo_ui.edicao_especial_tela import JanelaDividir, JanelaPavimentos
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.capturar_met20e import galpao
    from tools.exemplo_3d import edificio_exemplo
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    ini = os.path.join(saida, "tm2.ini")

    def foto(w, nome):
        fim = time.monotonic() + 1.2
        while time.monotonic() < fim:
            app.processEvents()
        w.screen().grabWindow(0, w.x(), w.y(), w.width(), w.height()).save(os.path.join(saida, f"IU.TM2-{nome}.png"))
        print(nome, flush=True)

    def tempo(rotulo, comando, n=9):
        medidas = []
        for _ in range(n):
            t = time.perf_counter()
            comando()
            medidas.append((time.perf_counter() - t) * 1000)
        print(f"{rotulo}: mediana {statistics.median(medidas):.1f} ms, máximo {max(medidas):.1f} ms", flush=True)

    ed = arquivo.abrir(sys.argv[2]).projeto.edificios[0] if len(sys.argv) > 2 else edificio_exemplo()
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas))
    v = max(pav.vigas, key=ee.comprimento)
    (x0, y0), (x1, y1) = v.pontos[:2]
    mx, my, nx, ny = (x0 + x1) / 2, (y0 + y1) / 2, y0 - y1, x1 - x0
    linha = ((mx - nx, my - ny), (mx + nx, my + ny))
    tempo("dividir em 4", lambda: ee.dividir(ed, [v.id], partes=4))
    tempo("ajustar ponta", lambda: ee.ajustar_na_linha(ed, [v.id], *linha))
    tempo("cortar por linha", lambda: ee.cortar_por_linha(ed, [v.id], *linha, v.pontos[0]))
    tempo("copiar o pavimento para outro", lambda: ee.copiar_para_pavimentos(
        ed, [x.id for x in (*pav.vigas, *pav.lajes)], [next(p.id for p in ed.pavimentos if p is not pav)]))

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
    vigas = {x.nome: x for x in tipo.vigas}

    def escolher(*nomes):
        j._selecionar_do_3d(frozenset(vigas[n].id for n in nomes))  # noqa: SLF001
    foto(j, "0-botoes")
    escolher("V1", "V2", "V3")
    d = JanelaDividir(["V1", "V2", "V3"], 14.0, j)
    d.partes.setValue(3)
    d.show()
    d.move(700, 380)
    foto(j, "1-dividir")
    d.hide()
    j.registro.executar("editar.ajustar_ponta")
    planta.ponto_escolhido((15.0, -1.0))
    planta.mover_cursor(QPointF(planta.canvas.mapFromScene(15.0, 11.0)))
    foto(j, "2-linha-do-ajuste")
    planta.ponto_escolhido((15.0, 11.0))
    foto(j, "3-pontas-ajustadas")
    j.pilha_desfazer.undo()
    escolher("V1", "V2", "V3")
    j.comandos_modelador.especial.menu_cortar().actions()[1].trigger()
    for q in ((5.5, -1.0), (8.0, 11.0)):
        planta.ponto_escolhido(q)
    planta.concluir_e_selecionar()
    foto(j, "4-cortadas-pelo-contorno")
    j.pilha_desfazer.undo()
    d = JanelaPavimentos(3, [(p.id, p.nome, p.cota) for p in sorted(ed.pavimentos, key=lambda p: -p.cota)], tipo.id, j)
    d._marcar(d.lista.item(0).checkState().Checked)  # noqa: SLF001
    d.show()
    d.move(700, 300)
    foto(j, "5-copiar-para-pavimentos")
    d.hide()
    j.hide()
    p, g = galpao()
    m = JanelaPrincipal(QSettings(ini, QSettings.Format.IniFormat))
    m.definir_projeto(p)
    m.selecionar_na_arvore(m.nos["Edifícios"].child(0).data())
    w = m.abrir_nos_e_barras()
    w.move(0, 0)
    w.resize(1760, 1000)
    w.quadro_3d.enquadrar()
    w.definir_selecao({b.id for b in g.barras_metalicas[:2]})
    menu = w.botao_editar.menu()
    menu.popup(w.botao_editar.mapToGlobal(w.botao_editar.rect().bottomLeft()))
    foto(w, "6-nos-e-barras")
    os.remove(ini)
    os._exit(0)
