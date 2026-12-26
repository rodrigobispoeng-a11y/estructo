"""AS.5: capturas da escada metálica e do guarda-corpo na vista de trabalho e no 3D.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as5.py <pasta de saída>"""
import os
import sys


def mezanino(**v):
    """Um piso de aço a 3,40 m, com a escada de chapa por fora e o guarda-corpo dela e das vigas."""
    from estructo.modelo import Edificio, Material, Pavimento, Projeto
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from estructo.modelo import pre_moldado as pm
    from tests.test_macros_metalicas_met20d import _por
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", 3.4, 3.4, "Cobertura")]
    e = Edificio("Mezanino", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=pavs)
    p = Projeto(edificios=[e], materiais=[Material("C30", 30.0)])
    for k, (x, y) in enumerate(((0.0, 0.0), (6.0, 0.0), (0.0, 5.0), (6.0, 5.0)), 1):
        e.pilares.append(el.Pilar(nome=f"P{k}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id,
                                  lances=[el.LancePilar(pavs[1].id, perfil="HP 250 × 62,0")]))
    for k, (a, b) in enumerate(((0, 1), (2, 3), (0, 2), (1, 3)), 1):
        pts = [(e.pilares[i].x, e.pilares[i].y) for i in (a, b)]
        pavs[1].vigas.append(el.Viga(nome=f"V{k}", pontos=pts, perfil="W 250 × 32,7" if k < 3 else "W 310 × 38,7", apoios=[e.pilares[a].id, e.pilares[b].id]))
    escada = _por(e, cj.ESCADA, [(3.0, -6.1, 0.0), (3.0, 0.0, 3.4)], **v)
    grade = _por(e, cj.ESCADA, [(1.5, 11.0, 0.0), (1.5, 5.0, 3.4)], degrau=cj.DE_GRADE, patamares="1", **v)
    _por(e, cj.GUARDA_CORPO, base=[escada.barras["LE1"], escada.barras["LD1"]])
    _por(e, cj.GUARDA_CORPO, base=[grade.barras["LE1"], grade.barras["LD1"]], fechar=cj.BALAUSTRES, fixacao=cj.COM_PLACA)
    _por(e, cj.GUARDA_CORPO, base=[pavs[1].vigas[2].id, pavs[1].vigas[3].id], fixacao=cj.COM_PLACA, piso_segura=True)          # o piso do mezanino, que não está lançado
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import vistas_trabalho as vt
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
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.5-{nome}.png"))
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
    v3.orientar((1, -1, 1))
    QTest.qWait(1500)
    v3.definir_fundo_escuro(False)
    foto(j, "3d")
    ids = {x.nome: x.id for x in (*ed.chapas_metalicas, *ed.barras_metalicas)}
    patamar = next(n for n in ids if n.startswith("ES2.PT") and n[6:].isdigit())
    for nome, pecas, de in (("pe", ("ES1.PBE", "ES1.PBD", "ES1.DG1", "ES1.DG2"), (1, -1, 1)), ("topo", ("ES1.CTE", "ES1.CTD"), (1, -1, -1)),
                            ("patamar", (patamar,), (1, 1, 1)), ("patamar-por-baixo", (patamar,), (1, 1, -1)),
                            ("corrimao", ("GC1.ACS3", "GC1.APL3", "GC1.ACS4"), (-1, -1, 0.6)),
                            ("corrimao-pe", ("GC1-ACI.1", "GC1-ACJ.1", "GC1-AM1"), (1, 0.15, 0.1)),
                            ("corrimao-topo", ("GC1-ACI.5", "GC1-ACJ.5", "GC1-AM10"), (1, 0.15, 0.1))):
        v3.orientar(de)
        v3.enquadrar([ids[x] for x in pecas])
        QTest.qWait(500)
        foto(j, nome)
    por_nome = {c.nome: c for c in ed.conjuntos_metalicos}
    w = j.abrir_macro_metalica("Escada")
    w.resize(1600, 950)
    w.abrir_vista(vt.por_dois_pontos((3.0, -6.1, 0.0), (3.0, 0.0, 0.0), "Lado da escada"))
    w._mostrar_macro(por_nome["ES1"], True)
    foto(w, "escada")
    w._mostrar_macro(por_nome["GC1"], True)
    foto(w, "guarda-corpo")
    w.hide()
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1050)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 1050)
    janela.show()
    t.setHtml(relatorio.pagina(ctx))
    t.show()
    foto(janela, "relatorio")
    degrau = next(p for p in r.perfis if p.tipo == "Degrau de escada")
    t.setHtml(relatorio.pagina_do_elemento(ctx, degrau.elemento_id))
    foto(janela, "degrau")
    t.setHtml(relatorio.pagina_do_elemento(ctx, next(p for p in r.perfis if p.tipo == "Guarda-corpo").elemento_id))
    foto(janela, "montante")
    t.setHtml(relatorio.pagina_do_elemento(ctx, next(p for p in r.perfis if p.nome.endswith("-topo")).elemento_id))
    foto(janela, "contas-topo")
    sys.stdout.flush()
    os._exit(0)
