"""VI.10e6: capturas do comando Rampa numa escada de dois lances com patamar em nível auxiliar, lançada pelos cliques, e os tempos.

xvfb-run -s "-screen 0 1760x1000x24" python tools/bench/capturar_vi10e6.py <pasta de saída>"""
import os
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.analitico import rampas
    from estructo.modelo import Edificio, NivelAuxiliar, Obra, Pavimento, Projeto, validar
    from estructo.modelo import elementos as el
    from estructo.modelo.niveis import NivelVinculado
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.lancamento_rampa import DadosRampa
    from estructo_ui.tema.qt import aplicar_tema
    ed = Edificio("Exemplo", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 2.88, "Tipo"), Pavimento("Superior", 5.88, 3.0, "Tipo")])
    fund, ter, sup = ed.pavimentos
    for k, (x, y) in enumerate(((0, 0), (6, 0), (0, 2.5), (6, 2.5), (0, 7), (6, 7)), 1):
        p = el.Pilar(f"P{k}", id=f"P{k}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=ter.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.25, 0.25
        ed.pilares.append(p)
    eixos = [((0, 0), (6, 0)), ((0, 2.5), (6, 2.5)), ((0, 7), (6, 7)), ((0, 0), (0, 7)), ((6, 2.5), (6, 7))]
    for pav in (ter, sup):
        pav.vigas += [el.Viga(f"V{k}", b=0.20, h=0.50, pontos=[tuple(map(float, q)) for q in r]) for k, r in enumerate(eixos, 1)]
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 2.5), (6.0, 2.5), (6.0, 7.0), (0.0, 7.0)], espessura=0.12))
    ter.vigas.append(el.Viga("V6", b=0.20, h=0.50, pontos=[(6.0, 0.0), (6.0, 2.5)]))
    ter.lajes.append(el.Laje("L2", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 2.5), (0.0, 2.5)], espessura=0.12))
    sup.niveis_auxiliares = [NivelAuxiliar(1, 1.44, "Patamar")]
    sup.vigas.append(el.Viga("VP", b=0.20, h=0.40, pontos=[(6.0, 0.0), (6.0, 2.5)], nivel_auxiliar=1))
    sup.lajes.append(el.Laje("L2", contorno=[(4.6, 0.12), (6.0, 0.12), (6.0, 2.38), (4.6, 2.38)], espessura=0.12, nivel_auxiliar=1))
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]))

    def girar(n=60):
        for _ in range(n):
            app.processEvents()

    def foto(w, nome):
        girar()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"VI10e6-{nome}.png"))
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    planta = j.abas_centrais.currentWidget().plantas["Planta"]
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(sup.id))
    girar(200)
    planta.enquadrar()
    j.iniciar_rampa()
    d = j._dialogo_rampa
    d.campo_fim.definir_valor(f"{sup.id}#1")
    d.campo_espessura.definir_valor(0.15)
    d.campo_permanente.definir_valor(1.0)
    d.campo_variavel.definir_valor(3.0)
    foto(d, "janela")
    dados = d.dados()
    d.reject()

    def lancar(dados, cliques, previa=None):
        j.comecar_rampa(dados)
        for k, q in enumerate(cliques):
            if previa and k == len(cliques) - 1:
                planta.ponto_cursor = q
                planta._atualizar_marcador()
                girar(100)
                planta.enquadrar()
                planta.ponto_cursor = q
                planta._atualizar_marcador()
                foto(j, previa)
            t = time.perf_counter()
            planta.ponto_escolhido(q)
            print(f"clique {k + 1}: {(time.perf_counter() - t) * 1000:.0f} ms")
            girar(60)
        print(j.statusBar().currentMessage())
    lancar(dados, [(1.0, 0.12), (1.0, 1.2), (4.5, 0.7)], "previa")
    lancar(DadosRampa(NivelVinculado(sup.id, 0.0, 1), NivelVinculado(sup.id), "Retangular", 0.15, 1.0, 3.0),
           [(4.6, 1.3), (4.6, 2.38), (0.1, 1.8)])
    girar(200)
    for x in validar(j.projeto):
        print(x.severidade, x.caminho.split(".")[-1], x.mensagem)
    print("grupo", len(rampas.grupo(ed, sup.id)), "perdidas", rampas.ligacoes_perdidas(ed, sup.id))
    print([(x.nome, x.contorno, x.rampa, x.rampa_apoiada) for x in sup.lajes if x.rampa])
    from estructo_ui.vista3d.widget import Vista3D
    (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    ids = [x.id for x in (*sup.lajes, *sup.vigas) if getattr(x, "rampa", None) or x.nivel_auxiliar]

    def dividir(a, b):
        divisor.setSizes([a * 250, b * 250])
        girar(200)
    dividir(1, 1)
    planta.enquadrar()
    v3.enquadrar(ids)
    foto(j, "planta-3d")
    j._selecionar_do_3d([next(x.id for x in sup.lajes if x.rampa)])
    girar(80)
    foto(j, "painel")
    from PySide6.QtWidgets import QTabBar
    for barra in j.findChildren(QTabBar):
        for k in range(barra.count()):
            if barra.isVisible() and barra.tabText(k) == "Lajes":
                barra.setCurrentIndex(k)
    foto(j, "botao")
    sys.stdout.flush()
    os._exit(0)                       # sem a pergunta de salvar ao fechar
