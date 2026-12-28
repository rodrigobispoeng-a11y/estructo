"""AS.10: capturas da escada marinheiro na vista de trabalho, no 3D e no relatório.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as10.py <pasta de saída>"""
import os
import sys


def galpao():
    """Um galpão com três escadas: num pilar, nas longarinas do fechamento e numa parede."""
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_macros_metalicas_met20d import _galpao, _por
    p, e = _galpao(2)
    lado = {"u": (0.0, 1.0, 0.0), "normal": (1.0, 0.0, 0.0)}
    _por(e, cj.FECHAMENTO, [(0.0, 0.0, 0.0), (0.0, 5.0, 0.0), (0.0, 5.0, 6.0), (0.0, 0.0, 6.0)], **lado)
    _por(e, cj.MARINHEIRO, [(0.0, 2.5, 0.0), (0.0, 2.5, 6.0)], lado=cj.ATRAS, fixacao=cj.NO_PERFIL, **lado)
    _por(e, cj.MARINHEIRO, [(0.0, 0.0, 0.0), (0.0, 0.0, 6.0)], lado=cj.ATRAS, fixacao=cj.NO_PERFIL)
    _por(e, cj.MARINHEIRO, [(6.0, -1.0, 0.0), (6.0, -2.0, 0.0)], altura=6.0)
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
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.10-{nome}.png"))
    projeto, ed = galpao()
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
    v3.orientar((-1, -1, 0.7))
    QTest.qWait(1000)
    foto(j, "3d")
    ids = {x.nome: x.id for x in (*ed.chapas_metalicas, *ed.barras_metalicas)}
    por_nome = {c.nome: c for c in ed.conjuntos_metalicos}
    dela = {n: list(c.criadas.values()) + list(c.barras.values()) for n, c in por_nome.items()}
    for nome, pecas, de in (("na-longarina", dela["EM1"], (-1, -1, 0.5)), ("no-pilar", dela["EM2"], (-1, -1, 0.5)), ("na-parede", dela["EM3"], (-1, -1, 0.5)),
                            ("fixacao-longarina", [ids["EM1.PLE2"], ids["EM1.PLD2"]], (-1, 1, 0.6)),
                            ("fixacao-pilar", [por_nome["EM2"].barras["TV2"]], (-1, 1, 0.6)),
                            ("pe", [ids["EM3.PPE"], ids["EM3.PPD"], ids["EM3.PLE1"]], (-1, -1, 0.6)),
                            ("gaiola", [ids["EM3.AR1"], ids["EM3.AR2"]], (-1, -1, 0.8))):
        v3.orientar(de)
        v3.enquadrar(pecas)
        QTest.qWait(500)
        foto(j, nome)
    w = j.abrir_macro_metalica("Escada marinheiro")
    w.resize(1600, 950)
    w.abrir_vista(vt.por_dois_pontos((0.0, 0.0, 0.0), (0.0, 5.0, 0.0), "Parede A"))
    w._mostrar_macro(por_nome["EM1"], True)  # noqa: SLF001
    foto(w, "painel")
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
    for parte in ("fixação", "gaiola"):
        t.setHtml(relatorio.pagina_do_elemento(ctx, next(p for p in r.perfis if p.nome == f"EM3-{parte}").elemento_id))
        foto(janela, f"contas-{parte}")
    sys.stdout.flush()
    os._exit(0)
