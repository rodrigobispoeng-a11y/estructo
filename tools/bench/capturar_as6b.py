"""AS.6b: capturas das nervuras embaixo da chapa xadrez no 3D, no painel, no relatório e na prancha da peça.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as6b.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    import copy
    from types import SimpleNamespace

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.folha.editor_documento import janela_do_documento
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from tools.bench.capturar_as6 import plataforma
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.6b-{nome}.png"))
    projeto, ed = plataforma()
    # à esquerda, a mesma chapa com cantoneiras no lugar da grade
    c = copy.deepcopy(ed.conjuntos_metalicos[0])
    c.parametros.update(piso=cj.DE_XADREZ, nervura=cj.CANTONEIRA, largura=1.2, comprimento=3.0)
    cm.aplicar(ed, cj.lancar(ed, c))
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    QTest.qWait(1500)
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
    for nome, peca in (("barra-chata", "PM2.PL2.1"), ("cantoneira", "PM1.PL1.1")):
        v3.orientar((1, -1, -1))
        v3.enquadrar([ids[peca]])
        QTest.qWait(500)
        foto(j, nome)
    w = j.abrir_macro_metalica(cj.PISO)
    w.resize(1600, 950)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Mezanino"))
    w._mostrar_macro(next(c for c in ed.conjuntos_metalicos if c.nome == "PM2"), True)  # noqa: SLF001
    rolagem = w.painel.rolagem.verticalScrollBar()
    rolagem.setValue(190)
    foto(w, "painel")
    w.hide()
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 700)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 700)
    janela.show()
    t.show()
    for x in [p for p in r.perfis if p.tipo == "Peça de piso"]:
        print(x.nome, round(x.aproveitamento, 2), x.avisos, x.motivo)
        t.setHtml(relatorio.pagina_do_elemento(ctx, x.elemento_id))
        foto(janela, f"verificacao-{x.nome}")
    janela.hide()
    docs = md.documentos(ed, projeto.criterios)[0]
    for nome, peca in (("prancha-barra-chata", "PM2.PL2.1"), ("prancha-cantoneira", "PM1.PL1.1")):
        doc = next(d for d in docs if ids[peca] in repr(d.aplicacao) and d.nome.startswith("CJ"))
        editor = janela_do_documento(doc)
        editor.resize(1750, 1040)
        editor.show()
        QTest.qWait(800)
        foto(editor, nome)
        editor.hide()
    sys.stdout.flush()
    os._exit(0)
