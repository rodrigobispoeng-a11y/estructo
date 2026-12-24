"""K.9d4: capturas das escadas em L, em U e helicoidal lançadas no modelo: planta e 3D, lançamento, ajuda e janela.

xvfb-run -s "-screen 0 1760x1000x24" python tools/bench/capturar_k9d4.py <pasta de saída>"""
import math
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import elementos as el
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    ed = Edificio("Exemplo", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 2.88, "Tipo"),
        Pavimento("Superior", 5.88, 3.0, "Tipo")])
    fund, ter, sup = ed.pavimentos
    for k, (x, y) in enumerate(((0, 0), (5, 0), (11, 0), (15, 0), (0, 5), (5, 5), (11, 5), (15, 5)), 1):
        p = el.Pilar(f"P{k}", id=f"P{k}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=ter.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        ed.pilares.append(p)
    eixos = [((0, 0), (15, 0)), ((0, 5), (15, 5)), ((0, 0), (0, 5)), ((5, 0), (5, 5)), ((11, 0), (11, 5)), ((15, 0), (15, 5))]
    for pav in (ter, sup):
        nomes = eixos + ([((0, 3.84), (5, 3.84))] if pav is sup else [])
        pav.vigas += [el.Viga(f"V{k}", b=0.20, h=0.50, pontos=[tuple(map(float, q)) for q in r]) for k, r in enumerate(nomes, 1)]
    ter.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (15.0, 0.0), (15.0, 5.0), (0.0, 5.0)], espessura=0.12))
    comuns = dict(largura=1.20, espelho=0.18, piso=0.28, desnivel_inicio=2.88, desnivel_fim=0.0,
                  cargas=[el.CargaAplicada("Permanente", 1.0, "revestimento"), el.CargaAplicada("Variável", 3.0, "uso")])

    def apoios(pe, topo):
        return [el.ApoioEscada(ter.vigas[pe].id, "Viga", "Início"), el.ApoioEscada(sup.vigas[topo].id, "Viga", "Fim")]
    sup.escadas += [
        el.Escada("E1", tipo="Em L", pontos=[(0.0, 1.0), (1.0, 1.0)], espessura=0.15, apoios=apoios(2, 6), **comuns),
        el.Escada("E2", tipo="Em U", pontos=[(5.0, 1.2), (6.0, 1.2)], espessura=0.15, vao_central=0.20, patamar_comprimento=1.2,
                  apoios=apoios(3, 3), **comuns),
        el.Escada("E3", tipo="Helicoidal", pontos=[(11.0, 1.0), (12.0, 1.0)], espessura=0.18, raio=16 * 0.28 / math.pi,
                  apoios=apoios(4, 4), **comuns)]
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]))

    def girar(n=40):
        for _ in range(n):
            app.processEvents()

    def foto(w, nome):
        girar()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"K9d4-{nome}.png"))
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    planta = j.abas_centrais.currentWidget().plantas["Planta"]
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(sup.id))
    girar(200)
    planta.enquadrar()
    from estructo.modelo import validar
    for x in validar(j.projeto):
        print(x.severidade, x.caminho.split(".")[-1], x.mensagem)
    from estructo_ui.vista3d.widget import Vista3D
    (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()

    def dividir(a, b):
        divisor.setSizes([a * 250, b * 250])
        girar(200)
    dividir(3, 2)
    v3.enquadrar([e.id for e in sup.escadas])
    planta.enquadrar()
    foto(j, "planta-3d")
    for escada in sup.escadas:
        j._selecionar_do_3d([escada.id])
        girar(80)
        foto(j, f"painel-{escada.tipo.replace(' ', '-')}")
    assert j.abrir_escada()
    jan = j._escadas_especiais
    girar(80)
    foto(jan, "janela-do-modelo")
    jan.close()
    dividir(1, 5)
    v3.enquadrar([e.id for e in sup.escadas])
    foto(j, "3d")
    from estructo_ui.janelas.lancamento_escada import DialogoEscada
    d = DialogoEscada(ed, sup.id, "Em L", j)
    d.show()
    foto(d, "lancamento")
    d.close()
    j.close()
