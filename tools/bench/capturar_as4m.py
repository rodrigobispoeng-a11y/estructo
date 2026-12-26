"""AS.4m: a tesoura de banzo curvo lançada pelo painel, com terças e contraventamento: o uso passo a passo (quadros do GIF), o 3D, a verificação e as folhas.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as4m.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path[:0] = [RAIZ, os.path.join(RAIZ, "tools", "bench")]
    from types import SimpleNamespace

    import capturar_as4a
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_macros_metalicas_met20d import _galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome, n=40):
        for _ in range(n):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.4m-{nome}.png"))
        print(nome)
    projeto, ed = _galpao()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    w = j.abrir_macro_metalica(cj.TESOURA)
    w.resize(1600, 950)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Pilares P1, P2"))
    quadro, painel = w.quadro, w.painel

    def ponto(q):
        t = quadro.na_tela(q)
        return QPoint(round(t.x()), round(t.y()))
    foto(w, "gif-1")
    painel.campos["contorno"].definir_valor(cj.ARCO_CURVO)
    painel._ao_mudar()                                                               # noqa: SLF001
    painel.campos["beiral"].definir_valor(0.8)
    painel._ao_mudar()                                                               # noqa: SLF001
    foto(w, "gif-2")
    QTest.mouseClick(quadro, Qt.MouseButton.LeftButton, pos=ponto((0.0, 6.0)))
    for k, x in enumerate((5.0, 9.0, 12.0), 3):
        QTest.mouseMove(quadro, ponto((x, 6.0)))
        foto(w, f"gif-{k}")
    QTest.mouseClick(quadro, Qt.MouseButton.LeftButton, pos=ponto((12.0, 6.0)))
    quadro.enquadrar()
    foto(w, "gif-6")
    macro = w.macro
    painel.campos["inferior"].definir_valor(cj.PARALELO)
    painel._ao_mudar()                                                               # noqa: SLF001
    foto(w, "gif-7")
    painel.botao_aplicar.click()
    foto(w, "gif-8")
    painel.campos["inferior"].definir_valor(cj.RETO)
    painel._ao_mudar()                                                               # noqa: SLF001
    painel.botao_aplicar.click()
    superiores = [i for k, i in w.macro.barras.items() if "|BS" in k and k.startswith("1|")]
    for tipo in (cj.TERCAS, cj.COBERTURA):
        w._mostrar_macro(None)                                                       # noqa: SLF001
        w.definir_selecao(superiores)
        w.usar(tipo)
        foto(w, f"gif-{9 if tipo == cj.TERCAS else 10}")
        painel.botao_aplicar.click()
    foto(w, "gif-11")
    w.abrir_3d()
    w.definir_selecao(())
    w.quadro_3d.enquadrar()
    foto(w, "gif-12")
    print([(c.nome, len(c.barras)) for c in ed.conjuntos_metalicos])
    w.hide()
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    banzo = next(b for b in ed.barras_metalicas if b.flecha)
    for x in r.perfis:
        if x.elemento_id == banzo.id or not x.verificado:
            print(x.nome, x.perfil, x.motivo, [(v.nome, round(v.solicitante, 1), round(v.resistente, 1)) for v in x.verificacoes])
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1050)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 1050)
    janela.show()
    t.show()
    t.setHtml(relatorio.pagina_do_elemento(ctx, banzo.id))
    foto(janela, "verificacao")
    capturar_as4a.folhas(projeto, ed, saida, "AS.4m")
    sys.stdout.flush()
    os._exit(0)
