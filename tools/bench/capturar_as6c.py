"""AS.6c: capturas do requadro da abertura larga do piso metálico no 3D, na planta e no relatório.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as6c.py <pasta de saída>"""
import os
import sys

COTA = 3.4


def plataforma():
    """Um mezanino de 10 × 5 m com vigas a cada 2,50 m: a grade com uma abertura de 1,20 × 1,60 m no meio de um vão."""
    from estructo.modelo import Edificio, Material, Pavimento, Projeto
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from estructo.modelo import pre_moldado as pm
    from tests.test_macros_metalicas_met20d import _por
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", COTA, COTA, "Cobertura")]
    e = Edificio("Mezanino", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=pavs)
    p = Projeto(edificios=[e], materiais=[Material("C30", 30.0)])
    for k, (x, y) in enumerate(((x, y) for y in (0.0, 5.0) for x in (0.0, 5.0, 10.0)), 1):
        e.pilares.append(el.Pilar(nome=f"P{k}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id,
                                  lances=[el.LancePilar(pavs[1].id, perfil="HP 250 × 62,0")]))
    P, vigas = e.pilares, pavs[1].vigas
    for a, b in ((0, 1), (1, 2), (3, 4), (4, 5)):
        vigas.append(el.Viga(nome=f"V{len(vigas) + 1}", pontos=[(P[a].x, P[a].y), (P[b].x, P[b].y)], perfil="W 310 × 38,7", apoios=[P[a].id, P[b].id]))
    for x in (0.0, 2.5, 5.0, 7.5, 10.0):
        vigas.append(el.Viga(nome=f"V{len(vigas) + 1}", pontos=[(x, 0.0), (x, 5.0)], perfil="W 250 × 28,4"))
    canto = lambda x0, y0, x1, y1: [(x0, y0, COTA), (x1, y0, COTA), (x1, y1, COTA), (x0, y1, COTA)]
    _por(e, cj.PISO, [*canto(0.0, 0.0, 10.0, 5.0), *canto(3.2, 1.6, 4.4, 3.2)], grade="40 × 5 / 30 × 100")
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter, QWidget

    from estructo.aco import relatorio, requadros, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import conjuntos_metalicos as cj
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
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.6c-{nome}.png"))
    projeto, ed = plataforma()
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
    v3.orientar((1, -1, 1))
    QTest.qWait(1500)
    v3.definir_fundo_escuro(False)
    foto(j, "3d")
    por_nome = {x.nome: x.id for x in (*ed.chapas_metalicas, *ed.barras_metalicas, *ed.parafusos_metalicos)}
    requadro = [i for n, i in por_nome.items() if n.startswith("PM1-A1")]
    v3.orientar((1, -1, -1))
    v3.enquadrar(requadro)
    QTest.qWait(500)
    foto(j, "por-baixo")
    v3.orientar((-1, 1, -0.5))
    v3.enquadrar([por_nome["PM1-A1T1"]])
    QTest.qWait(300)
    v3._zoom_no_cursor(v3.width() // 2, v3.height() // 2, 2.0)  # noqa: SLF001
    QTest.qWait(500)
    foto(j, "ligacao")
    w = j.abrir_macro_metalica(cj.PISO)
    w.resize(1600, 950)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Mezanino"))
    w._mostrar_macro(next(c for c in ed.conjuntos_metalicos if c.nome == "PM1"), True)  # noqa: SLF001
    foto(w, "planta")
    w.hide()
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1050)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 1050)
    janela.show()
    t.show()
    for tipo, nome in ((requadros.LIGACAO, "verificacao-ligacao"), (bm.REQUADRO, "verificacao-barra")):
        x = max((q for q in r.perfis if q.tipo == tipo), key=lambda q: q.aproveitamento or 0.0)
        print(x.nome, x.aproveitamento, x.avisos, x.motivo, r.avisos)
        t.setHtml(relatorio.pagina_do_elemento(ctx, x.elemento_id))
        foto(janela, nome)
    sys.stdout.flush()
    os._exit(0)
