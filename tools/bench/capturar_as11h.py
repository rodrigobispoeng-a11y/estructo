"""AS.11h: capturas do topo da escada de longarina central em viga de concreto, com degrau de chapa e de madeira, no 3D e no relatório.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as11h.py <pasta de saída>"""
import os
import sys


def mezanino():
    """O piso de 9 × 5 m da AS.11c com vigas de concreto de 20 × 60 e duas escadas de longarina central com guarda-corpo."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from tests.test_macros_metalicas_met20d import _por
    from tools.bench import capturar_as11c
    p, e = capturar_as11c.mezanino()
    for lista in (e.conjuntos_metalicos, e.barras_metalicas, e.chapas_metalicas, e.parafusos_metalicos, e.soldas_metalicas):
        lista.clear()
    vigas = e.pavimentos[-1].vigas
    vigas[:] = [el.Viga(nome=x.nome, pontos=x.pontos, apoios=x.apoios, b=0.2, h=0.6) for x in vigas]
    for x, v in ((3.0, {}), (6.0, {"degrau": cj.DE_MADEIRA})):
        c = _por(e, cj.ESCADA_CENTRAL, [(x, -4.6, 0.0), (x, 0.0, 3.06)], **v)
        _por(e, cj.GUARDA_CORPO, base=[c.barras["LC1"]])
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        caminho = os.path.join(saida, f"AS.11h-{nome}.png")
        w.screen().grabWindow(w.winId()).save(caminho)
        return caminho
    projeto, ed = mezanino()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    QTest.qWait(1500)                      # o 3D monta depois da planta
    (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    v3.definir_modo("edificio")
    divisor.setSizes([60, 1300])
    QTest.qWait(1500)
    v3._concluir_recorte()  # noqa: SLF001
    v3.definir_fundo_escuro(False)
    ids = {x.nome: x.id for x in (*ed.chapas_metalicas, *ed.barras_metalicas)}
    ids.update({f"{c.nome}.{k}": i for c in ed.conjuntos_metalicos for k, i in c.criadas.items()})
    vistas = [("3d", None, (-0.6, -1, 0.6)), ("topo-por-baixo", ("EV1.CT", "EV1.DG16"), (-0.7, -0.8, -0.5)),
              ("madeira-por-baixo", ("EV2.CT", "EV2.DG16"), (-0.7, -0.8, -0.5)), ("topo-de-lado", ("EV1.CT", "EV1.DG16"), (-1, 0, 0))]
    for nome, pecas, de in vistas:
        v3.orientar(de)
        if pecas:
            v3.enquadrar([ids[x] for x in pecas])
        QTest.qWait(700)
        foto(v3 if pecas else j, nome)
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1050)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 1050)
    janela.show()
    t.show()
    t.setHtml(relatorio.pagina_do_elemento(ctx, next(p for p in r.perfis if p.nome == "EV1-topo").elemento_id))
    foto(janela, "contas-topo")
    print([(p.nome, round(float(x.aproveitamento), 2), x.nome) for p in r.perfis for x in p.verificacoes if x.aproveitamento > 1.0], flush=True)
    os._exit(0)
