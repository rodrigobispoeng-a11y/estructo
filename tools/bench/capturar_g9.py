"""G.9: capturas do pavimento isolado com as lajes (23/12/2026).

capturar_g9.py <raiz do repo> <projeto .estr> <pasta de saída> <nome do pavimento>

Roda o global, abre a janela Processar em «Só o pavimento», processa a planta e grava a janela e o painel Processamento.
Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, estr, saida, nome = sys.argv[1:5]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])

    from estructo import processamento as pr
    from estructo.modelo import arquivo as arq
    from estructo_ui.janelas.processamento import JanelaProcessamento
    from estructo_ui.tema.qt import aplicar_tema
    from tools import emitir_obra as eo
    aplicar_tema(app)
    projeto = arq.abrir(estr)
    e = projeto.edificios[0]
    pav = next(p for p in e.pavimentos if p.nome == nome)
    j = eo.janela_sem_dialogos(projeto, e)
    j.consistencia_da_planta = lambda: ([], [])
    t = time.perf_counter()
    j.processar_global(pr.ESFORCOS_E_ARMADURAS, edificio=e, detalhar=True)
    print("global s", round(time.perf_counter() - t, 1), flush=True)

    def aceitar(w):
        w.planta.setCurrentIndex(w.planta.findData(pav.id))
        w.resize(980, 660)
        w.show()
        for _ in range(5):
            app.processEvents()
        w.grab().save(os.path.join(saida, "G9-1-janela-processar.png"))
        w.hide()
        return 1
    JanelaProcessamento.exec = aceitar
    j.lista_processamento.clear()
    t = time.perf_counter()
    j.processar(so_pavimento=True)
    print("pavimento s", round(time.perf_counter() - t, 1), flush=True)
    linhas = [j.lista_processamento.item(k).text() for k in range(j.lista_processamento.count())]
    print("\n".join(linhas), flush=True)
    j.lista_processamento.setParent(None)
    j.lista_processamento.resize(980, 22 * len(linhas) + 16)
    j.lista_processamento.show()
    for _ in range(5):
        app.processEvents()
    j.lista_processamento.grab().save(os.path.join(saida, "G9-2-painel-processamento.png"))
    os._exit(0)
