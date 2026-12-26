"""AS.9i: carga concentrada na laje de steel deck: a macro, a janela da laje e a prancha.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9i.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication, QLabel

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.laje_mista import JanelaLajeMista
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.capturar_as9l import piso
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.9i-{nome}.png"))
    projeto, ed = piso(carga_concentrada=5.0)
    for d in md.documentos(ed, projeto.criterios)[0]:
        if "steel deck" in d.nome:
            saida_folha.exportar_pdf_documento(d, os.path.join(saida, f"AS.9i-{d.nome.replace(' ', '-').replace('/', '-')}.pdf"))
            print(d.nome)
    w = JanelaLajeMista(projeto, ed, lambda _n: None)
    w.show()
    w.itens.scrollToBottom()
    foto(w, "janela")
    w.close()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    v = j.abrir_macro_metalica(cj.AREA)
    v.resize(1750, 1000)
    v.abrir_vista(next(x for x in v.vistas if x.nome == "Cobertura"))
    v.abrir_macro(ed.conjuntos_metalicos[0].id)
    for _ in range(20):
        app.processEvents()
    grupo = next(r for r in v.painel.rolagem.findChildren(QLabel) if "Contato, ao longo" in r.text())
    v.painel.rolagem.ensureWidgetVisible(grupo, 0, 300)
    foto(v, "macro")
    sys.stdout.flush()
    os._exit(0)
