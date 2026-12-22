"""G14V.14: «Gerar viewer» com os relatórios, do processamento global ao HTML, e a captura do diálogo.

capturar_viewer_relatorios.py <projeto .estr> <pasta de saída>   (QT_QPA_PLATFORM=offscreen serve)"""
import os
import sys
import time

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    estr, saida = (os.path.abspath(p) for p in sys.argv[1:3])
    os.makedirs(saida, exist_ok=True)
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo import processamento as pr
    from estructo.modelo import arquivo as arq
    from estructo_ui import relatorios_viewer as rv
    from estructo_ui.janelas.opcoes_viewer import DialogoOpcoesViewer
    from estructo_ui.tema.qt import aplicar_tema
    from tools import emitir_obra as eo
    aplicar_tema(app)
    projeto = arq.abrir(estr)
    ed = projeto.edificios[0]
    j = eo.janela_sem_dialogos(projeto, ed)
    t = time.time()
    j.processar_global(tuple(g[0] for g in pr.GRUPOS), edificio=ed, detalhar=True)
    print(f"global {time.time() - t:.1f} s", flush=True)
    d = DialogoOpcoesViewer([], True, None, None, relatorios=rv.situacao(j._contexto_do_viewer(ed)))
    d.show()
    app.processEvents()
    d.grab().save(os.path.join(saida, "dialogo.png"))
    opcoes = {**d.opcoes(), "logins": [], "armaduras": False}
    print(opcoes, d.nota_relatorios.text(), flush=True)
    j.pedir_opcoes_viewer = lambda: opcoes
    j.publicar_viewer = lambda _c: None
    t = time.time()
    c = j.gerar_viewer(ed, os.path.join(saida, "viewer.html"))
    print(f"viewer {time.time() - t:.1f} s, {os.path.getsize(c) / 1e6:.1f} MB; {j.statusBar().currentMessage()}")
    os._exit(0)
