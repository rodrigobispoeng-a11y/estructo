"""R.8: capturas e PDFs do Resumo estrutural, do Relatório geral de vigas e do Resumo de plantas e materiais.

capturar_r8.py <raiz do repo> <projeto .estr> <pasta de saída> [resultado.pkl]

Processa o global (com o detalhamento, para o aço), calcula a estabilidade e as flechas pelo mesmo caminho do botão da
página e grava um PDF por relatório e a captura do começo de cada página na janela de Relatórios. Com `resultado.pkl`,
(projeto, resultado) de uma rodada anterior: lê, se existir, em vez de processar (minutos); senão grava. Rodar com
xvfb-run e QT_QPA_PLATFORM=xcb para a captura ficar como a tela do Windows."""
import os
import pickle
import sys

if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    guardado = sys.argv[4] if len(sys.argv) > 4 else ""
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo import processamento as pr
    from estructo import relatorios_resultados as rr
    from estructo import resumo_estrutural as re_
    from estructo.modelo import arquivo as arq
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    if guardado and os.path.exists(guardado):
        with open(guardado, "rb") as f:
            projeto, resultado = pickle.load(f)
        edificio = projeto.edificios[0]
    else:
        from tools import emitir_obra as eo
        projeto = arq.abrir(estr)
        edificio = projeto.edificios[0]
        j = eo.janela_sem_dialogos(projeto, edificio)
        resultado = j.processar_global(tuple(g[0] for g in pr.GRUPOS), edificio=edificio, detalhar=True)
        if guardado:
            sys.setrecursionlimit(20000)
            with open(guardado, "wb") as f:
                pickle.dump((projeto, resultado), f)
    ctx = rr.Contexto(edificio, resultado, projeto=projeto)
    print("falhas:", re_.calcular_o_que_falta(ctx), flush=True)
    pav = next((p for p in edificio.pavimentos if p.tipo == "Tipo"), edificio.pavimentos[-1])
    janela = JanelaRelatorioGlobal([], contexto=ctx)
    janela.resize(1280, 1500)
    janela.show()
    for nome, endereco in (("resumo-estrutural", "resumo"), ("relatorio-geral-de-vigas", f"geral/vigas/{pav.id}"),
                           ("resumo-de-plantas-e-materiais", "materiais")):
        janela.ir(endereco)
        app.processEvents()
        folhas = janela.exportar_pdf(os.path.join(saida, nome + ".pdf"))
        janela.grab().save(os.path.join(saida, nome + ".png"))
        print(nome, folhas, "folhas", flush=True)
    os._exit(0)
