"""AS.9l2: vibração do piso de steel deck: a macro e a janela da laje, com um GIF.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9l2.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image
    from PySide6.QtWidgets import QApplication, QLabel

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.laje_mista import JanelaLajeMista
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.capturar_as9l import piso
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    quadros = []

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        arquivo = os.path.join(saida, f"AS.9l2-{nome}.png")
        w.screen().grabWindow(w.winId()).save(arquivo)
        quadros.append(Image.open(arquivo).convert("RGB"))

    projeto, ed = piso(vibracao="Escritório com divisórias baixas")
    area = ed.conjuntos_metalicos[0]

    def macro(nome):
        j = JanelaPrincipal()
        j.resize(1760, 1050)
        j.show()
        j.definir_projeto(projeto)
        v = j.abrir_macro_metalica(cj.AREA)
        v.resize(1750, 1000)
        v.abrir_vista(next(x for x in v.vistas if x.nome == "Cobertura"))
        v.abrir_macro(area.id)
        for _ in range(20):
            app.processEvents()
        grupo = next(r for r in v.painel.rolagem.findChildren(QLabel) if "Uso do piso" in r.text())
        v.painel.rolagem.ensureWidgetVisible(grupo, 0, 300)
        foto(v, nome)
        v.close()
        j.close()

    def janela(nome):
        w = JanelaLajeMista(projeto, ed, lambda _n: None)
        w.show()
        w.itens.scrollToBottom()
        foto(w, nome)
        w.close()
    macro("macro-1")
    janela("janela-1")
    area.parametros |= dict(vibracao_forro=True, vibracao_divisorias="Poucas", vibracao_fachada=True)
    macro("macro-2")
    janela("janela-2")
    tela = max(q.width for q in quadros), max(q.height for q in quadros)
    telas = []
    for q in quadros:
        t = Image.new("RGB", tela, "white")
        t.paste(q, ((tela[0] - q.width) // 2, (tela[1] - q.height) // 2))
        telas.append(t)
    telas[0].save(os.path.join(saida, "AS.9l2-vibracao.gif"), save_all=True, append_images=telas[1:], duration=3000, loop=0)
    sys.stdout.flush()
    os._exit(0)
