"""SF.7: capturas da janela Processar com o global registrado (23/12/2026).

capturar_sf7.py <raiz do repo> <projeto .estr> <pasta de saída>

Grava a janela em quatro momentos: antes do global, depois dele, com uma viga alterada e depois do «Dimensionar vigas»; e
o processamento do pavimento liberado. Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])

    from estructo import execucao_global as eg
    from estructo import processamento as pr
    from estructo.modelo import arquivo as arq
    from estructo.modelo import comandos as cm
    from estructo_ui.janelas.processamento import JanelaProcessamento
    from estructo_ui.tema.qt import aplicar_tema
    from tools import emitir_obra as eo
    aplicar_tema(app)
    projeto = arq.abrir(estr)
    e = projeto.edificios[0]
    j = eo.janela_sem_dialogos(projeto, e)

    def capturar(nome, escopo=pr.GLOBAL):
        t = time.perf_counter()
        w = JanelaProcessamento(e, escopo, e.pavimentos[-1].id, j, projeto.criterios)
        abriu = time.perf_counter() - t
        w.resize(980, 660)
        w.show()
        for _ in range(5):
            app.processEvents()
        tela = w.grab()
        tela.save(os.path.join(saida, f"SF7-{nome}.png"))
        print(nome, f"| abriu em {abriu * 1000:.0f} ms |", w.resumo.text(), flush=True)
        w.close()

    def rodar(nome, grupos, detalhar):
        t = time.perf_counter()
        r = j.processar_global(grupos, edificio=e, detalhar=detalhar)
        print(nome, "s", round(time.perf_counter() - t, 1), "erros", r.erros, r.erros_vigas, flush=True)
    capturar("1-antes")
    rodar("global", pr.ESFORCOS_E_ARMADURAS, True)
    capturar("2-depois-do-global")
    capturar("3-pavimento-liberado", pr.PAVIMENTO)
    viga = next(p for p in e.pavimentos if p.vigas).vigas[0]
    j._executar_dominio(cm.alterar(e, viga.id, h=round(viga.h + 0.05, 3)))
    capturar("4-viga-alterada")
    rodar("dimensionar vigas", eg.DIMENSIONAR["vigas"], False)
    capturar("5-so-vigas-dimensionadas")
    os._exit(0)
