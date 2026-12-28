"""AS.6e: capturas da abertura poligonal e da circular do piso metálico, na vista de trabalho, no 3D e na prancha do rodapé curvo.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as6e.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.folha.editor_documento import janela_do_documento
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
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.6e-{nome}.png"))
    projeto, ed = plataforma()
    piso = ed.conjuntos_metalicos[0]
    piso.parametros["requadro"] = cj.SEMPRE
    cm.aplicar(ed, cj.lancar(ed, cj.com_aberturas(piso, [], [])))

    w = JanelaVistaTrabalho(projeto, ed, lambda dif: cm.aplicar(ed, dif) or True)
    w.resize(1600, 950)
    w.show()
    w.recarregar()
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Mezanino"))
    w._mostrar_macro(ed.conjuntos_metalicos[0])  # noqa: SLF001
    w.painel.forma_abertura.setCurrentText(cj.CIRCULAR)
    w.marcar_abertura()
    w.quadro.marcar((6.25, 2.4, COTA))
    w.quadro.marcar((6.95, 2.4, COTA))
    w.painel.forma_abertura.setCurrentText(cj.POLIGONAL)
    w.marcar_abertura()
    q = [(3.05, 1.5), (4.45, 1.5), (4.45, 2.6), (3.95, 3.3), (3.05, 3.3)]
    for x, y in q[:-1]:
        w.quadro.marcar((x, y, COTA))
    w.quadro._cursor = w.vista.no_plano((*q[-1], COTA))[:2]  # noqa: SLF001
    w.quadro.update()
    foto(w, "marcando-o-poligono")
    w.quadro.marcar((*q[-1], COTA))
    w.quadro.fechar_contorno()
    foto(w, "planta")
    print(w.painel.resumo.text(), ed.conjuntos_metalicos[0].aberturas)
    w.hide()

    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")

    def abrir_3d():
        QTest.qWait(1500)                  # o 3D monta depois da planta
        (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
        divisor = v3.parentWidget()
        while not isinstance(divisor, QSplitter):
            divisor = divisor.parentWidget()
        v3.definir_modo("edificio")
        divisor.setSizes([60, 1300])
        QTest.qWait(1500)
        v3._concluir_recorte()  # noqa: SLF001
        v3.definir_fundo_escuro(False)
        return v3
    v3 = abrir_3d()

    def rodapes(x0, x1):
        c = next(c for c in ed.conjuntos_metalicos if c.tipo == cj.PISO)
        por = {q.id: q for q in ed.chapas_metalicas}
        return [i for k, i in c.criadas.items() if i in por and k.startswith("PL") and "R" in k and x0 < por[i].origem[0] < x1]
    for nome, onde, rumo in (("circulo", (5.0, 7.5), (1, -1, 1.2)), ("poligono", (2.5, 5.0), (1, -1, 1.2)), ("requadro-por-baixo", (5.0, 7.5), (1, -1, -0.9))):
        v3.orientar(rumo)
        v3.enquadrar(rodapes(*onde))
        QTest.qWait(500)
        foto(j, nome)
    (piso,) = ed.conjuntos_metalicos
    cm.aplicar(ed, cj.lancar(ed, piso))
    docs = md.documentos(ed, projeto.criterios)[0]
    por = {q.id: q for q in ed.chapas_metalicas}
    curva, peca = (next(i for k, i in piso.criadas.items() if i in por and teste(por[i])) for teste in (lambda q: q.calandrada, lambda q: q.nome.endswith("PL2.2")))
    for nome, inicio, ident in (("prancha-do-rodape", "Chapa CH", curva), ("prancha-da-peca", "CJ", peca)):
        editor = janela_do_documento(next(d for d in docs if ident in repr(d.aplicacao) and d.nome.startswith(inicio)))
        editor.resize(1750, 1040)
        editor.show()
        foto(editor, nome)
        editor.hide()
    # com o guarda-corpo em volta das duas
    gc = _por(ed, cj.GUARDA_CORPO, base=[piso.id], onde=cj.SO_ABERTURAS)
    j.definir_projeto(projeto)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    v3 = abrir_3d()
    v3.orientar((1, -1, 1))
    v3.enquadrar(list(gc.barras.values()))
    QTest.qWait(500)
    foto(j, "guarda-corpo")
    sys.stdout.flush()
    os._exit(0)
