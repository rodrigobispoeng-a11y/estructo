"""IU.TM1: capturas do painel Propriedades com peças de tipos diferentes e dos conjuntos de propriedades, no edifício de
concreto e no galpão metálico, e o tempo da seleção mista (o clique até o painel pronto, sem a pintura).

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 2300x1000x24" python tools/bench/capturar_tm1.py <pasta de saída>"""
import os
import statistics
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.conjunto_propriedades import JanelaSalvarConjunto
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.capturar_met20e import galpao
    from tools.exemplo_3d import edificio_exemplo
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    ini = os.path.join(saida, "tm1.ini")

    def foto(w, nome):
        fim = time.monotonic() + 1.5
        while time.monotonic() < fim:
            app.processEvents()
        w.screen().grabWindow(0, w.x(), w.y(), w.width(), w.height()).save(os.path.join(saida, f"IU.TM1-{nome}.png"))
        print(nome, flush=True)

    def abrir(projeto):
        j = JanelaPrincipal(QSettings(ini, QSettings.Format.IniFormat))
        j.resize(1760, 1000)
        j.move(0, 0)
        j.show()
        j.definir_projeto(projeto)
        j.definir_arranjo("Planta e 3D")
        j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
        j.abrir_editor(j.vista_principal.alvo)
        return j

    def digitar(j, chave, texto):
        editor = j.inspector.campos[chave].editor
        editor.setText(texto)
        editor.textEdited.emit(texto)

    def tempo(j, ids, vazio=frozenset(), n=15):
        medidas = []
        for _ in range(n):
            j._selecionar_do_3d(vazio)  # noqa: SLF001
            app.processEvents()
            t = time.perf_counter()
            j._selecionar_do_3d(ids)  # noqa: SLF001
            medidas.append((time.perf_counter() - t) * 1000)
        return f"mediana {statistics.median(medidas):.0f} ms, máximo {max(medidas):.0f} ms"

    ed = edificio_exemplo()
    j = abrir(Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]))
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(tipo.id))
    for p in j._plantas():  # noqa: SLF001
        p.enquadrar()
    pilares, vigas = [p.id for p in ed.pilares], [v.id for v in tipo.vigas]
    todos = frozenset([*pilares, *vigas, *(x.id for x in tipo.lajes)])
    foto(j, "0-sem-selecao")
    print("um pilar (com a carga da abertura no máximo):", tempo(j, frozenset(pilares[:1])))
    print("um pilar e uma viga:", tempo(j, frozenset([pilares[0], vigas[0]])))
    print(f"pavimento inteiro ({len(todos)} peças):", tempo(j, todos))
    j._selecionar_do_3d(frozenset([*pilares[:3], *vigas[:2]]))  # noqa: SLF001
    foto(j, "1-pilares-e-vigas")
    digitar(j, "cobrimento", "3,5")
    digitar(j, "b", "25")
    foto(j, "2-alteracoes-marcadas")
    j.inspector.barra.botao_cancelar.click()
    j._selecionar_do_3d(todos)  # noqa: SLF001
    j.inspector.botao_tipos.menu().popup(j.inspector.botao_tipos.mapToGlobal(j.inspector.botao_tipos.rect().bottomLeft()))
    foto(j, "3-lista-de-tipos")
    j.inspector.botao_tipos.menu().hide()
    j._selecionar_do_3d(frozenset(vigas[:1]))  # noqa: SLF001
    d = JanelaSalvarConjunto(j.inspector)
    d.campo_nome.setEditText("Viga de periferia")
    d.marcar({"b", "h", "cobrimento", "divisor_torcao"})
    d.show()
    d.move(560, 250)
    foto(j, "4-salvar-conjunto")
    j.inspector.salvar_conjunto(d.nome(), d.valores() | {"b": 0.20, "h": 0.60})
    d.hide()
    j._selecionar_do_3d(frozenset(vigas[2:5]))  # noqa: SLF001
    j.inspector.carregar_conjunto("Viga de periferia")
    foto(j, "5-conjunto-carregado")
    j.inspector.barra.botao_cancelar.click()
    j.hide()
    p, g = galpao()
    m = abrir(p)
    m.abas_centrais.currentWidget().alternar_maximizada("3D")
    for v in m._vistas_3d():  # noqa: SLF001
        v.enquadrar()
    foto(m, "6-galpao")                                      # a cena 3D pronta antes da seleção
    vigas = [v.id for pav in g.pavimentos for v in pav.vigas if v.perfil]
    m._selecionar_do_3d(frozenset([*vigas[:4], *(b.id for b in g.barras_metalicas[:6])]))  # noqa: SLF001
    foto(m, "7-galpao-vigas-e-barras")
    os.remove(ini)
    os._exit(0)
