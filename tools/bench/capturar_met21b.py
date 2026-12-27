"""MET.21b: capturas do aproveitamento em cores e da janela «Otimizar perfis» num galpão de aço com vento.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met21b.py <pasta de saída>"""
import os
import sys


def galpao(contraventado: bool = True):
    from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import elementos as el
    from estructo.modelo import pre_moldado as pm
    f, m, c = Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", 4.0, 4.0, "Tipo"), Pavimento("Cobertura", 7.0, 3.0, "Cobertura")
    e = Edificio("Galpão", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=[f, m, c])
    e.vento.v0 = 35.0
    xs = (0.0, 6.0, 12.0)
    for k, (x, y) in enumerate([(x, y) for y in (0.0, 8.0) for x in xs], 1):
        p = el.Pilar(nome=f"P{k}", x=x, y=y, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
        p.lances = [el.LancePilar(z.id, perfil="W 310 × 52,0") for z in (m, c)]
        e.pilares.append(p)
    for pav, q in ((m, 9.0), (c, 1.0)):
        for k, (a, b) in enumerate([((0.0, y), (12.0, y)) for y in (0.0, 8.0)] + [((x, 0.0), (x, 8.0)) for x in xs], 1):
            pav.vigas.append(el.Viga(nome=f"V{k}", pontos=[a, b], perfil="W 310 × 38,7" if k < 3 else "W 360 × 44,6",
                                     cargas=[el.CargaAplicada("Permanente", q * 0.6, "piso"), el.CargaAplicada("Variável", q, "uso")]))

    def barra(a, b, perfil, funcao, **k):
        e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=a, fim=b, perfil=perfil, funcao=funcao, **k))
    for x in xs:
        for y in (0.0, 8.0):
            barra((x, y, 7.0), (x, 4.0, 8.5), "W 200 × 26,6", "Viga de cobertura")
    for y, z in ((1.33, 7.5), (2.67, 8.0), (4.0, 8.5), (5.33, 8.0), (6.67, 7.5)):
        barra((0.0, y, z), (12.0, y, z), "Ue 150 × 60 × 20 × 2,00", "Terça", carga_permanente=0.25, carga_variavel=0.45)
    rot = dict(articulada_inicio=True, articulada_fim=True)
    for y in (0.0, 8.0) if contraventado else ():
        for z0, z1 in ((0.0, 4.0), (4.0, 7.0)):
            barra((0.0, y, z0), (6.0, y, z1), "TC 88,90 × 3,00", "Contraventamento", **rot)
            barra((6.0, y, z0), (0.0, y, z1), "TC 88,90 × 3,00", "Contraventamento", **rot)
    p = Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[e])
    p.criterios.append(Criterio("metalicas_travamento_lateral", "Travado nas peças que chegam", "edifício", e.id))
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import validar
    from estructo.processamento import ESFORCOS_E_ARMADURAS, METALICAS
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    projeto, ed = galpao()
    for x in validar(projeto):
        print(x.severidade, x.caminho, x.mensagem)
    j.definir_projeto(projeto)

    def girar(n=30):
        for _ in range(n):
            app.processEvents()

    def foto(w, nome):
        girar()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"MET21b-{nome}.png"))

    def fechar_andamento():
        """A janela do processamento fica aberta com o resumo; fecha sozinha quando o resultado chega."""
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
    (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    j.processar_global((*ESFORCOS_E_ARMADURAS, METALICAS), "Processamento global", ed)
    girar()
    relatorios = next((w for w in app.topLevelWidgets() if w is not j and w.isVisible() and "elat" in w.windowTitle()), None)
    if relatorios is not None:
        foto(relatorios, "relatorios")
    v3.definir_modo("edificio")
    planta.botao_mapa.click()
    pecas = [ed.pilares[1].id, ed.pavimentos[2].vigas[3].id, ed.barras_metalicas[6].id]

    def tela(nome):
        for w in app.topLevelWidgets():              # os Relatórios abrem ao fim do processamento
            if w is not j and w.isVisible() and w.isWindow() and w.windowTitle():
                w.hide()
        divisor.setSizes([700, 700])
        girar(60)
        planta.enquadrar()
        v3.enquadrar(None)
        foto(j, nome)
    tela("antes")
    j._selecionar_do_3d([pecas[1]])
    foto(j, "peca-selecionada")
    j._selecionar_do_3d([])

    def na_janela():
        jan = j.janela_otimizar
        jan.calcular()
        foto(jan, "janela")
        jan.aplicar()
    QTimer.singleShot(500, na_janela)
    j.abrir_otimizar_perfis()
    tela("depois")
    relogio.stop()
    sys.stdout.flush()
    os._exit(0)                                  # sem a pergunta de salvar o projeto
