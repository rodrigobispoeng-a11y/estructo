"""AS.6d: capturas do guarda-corpo em volta do piso metálico, no 3D e na vista de trabalho.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as6d.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    from tests.test_macros_metalicas_met20d import _por
    from tools.bench.capturar_as6c import COTA, plataforma
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.6d-{nome}.png"))
    projeto, ed = plataforma()
    piso = ed.conjuntos_metalicos[0]
    piso.parametros["requadro"] = cj.SEMPRE
    cm.aplicar(ed, cj.lancar(ed, piso))
    (piso,) = ed.conjuntos_metalicos
    _por(ed, cj.ESCADA, [(7.0, -5.2, 0.0), (7.0, 0.0, COTA)])

    # na vista de trabalho: a ferramenta, um clique no piso e a prévia
    w = JanelaVistaTrabalho(projeto, ed, lambda dif: cm.aplicar(ed, dif) or True)
    w.resize(1600, 950)
    w.show()
    w.recarregar()
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Mezanino"))
    w.usar(cj.GUARDA_CORPO)
    w._peca_clicada(next(q.id for q in ed.chapas_metalicas if q.id in piso.criadas.values() and q.grade), False)  # noqa: SLF001
    foto(w, "planta")
    print(w.painel.resumo.text(), w.aplicar_macro())
    w.hide()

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
    gc = next(c for c in ed.conjuntos_metalicos if c.tipo == cj.GUARDA_CORPO)
    barras = {b.id: b for b in ed.barras_metalicas}

    def perto(x0, y0, x1, y1):
        return [i for i in gc.barras.values() if x0 <= barras[i].inicio[0] <= x1 and y0 <= barras[i].inicio[1] <= y1]
    for nome, onde, rumo, zoom in (("abertura", (3.0, 1.4, 4.6, 3.4), (1, -1, 1), 1.0), ("pe-do-montante", (9.9, 0.0, 10.1, 0.5), (-1, 1, 0.8), 1.6),
                                   ("chegada-da-escada", (5.0, -0.1, 8.5, 0.1), (1, -1.6, 1), 1.0)):
        v3.orientar(rumo)
        v3.enquadrar(perto(*onde))
        QTest.qWait(500)
        if zoom != 1.0:
            v3._zoom_no_cursor(v3.width() // 2, int(v3.height() * 0.6), zoom)  # noqa: SLF001
            QTest.qWait(400)
        foto(j, nome)
    sys.stdout.flush()
    os._exit(0)
