"""LF.1: capturas e tempos do submenu dos elementos na lista de emissão e na janela Emitir (Eng. Rodrigo, 25/12/2026).

capturar_lf1.py <raiz do repo> <arquivo .estr> <pasta de saída> [título da folha a abrir ...]

Mede abrir a lista, abrir uma folha e «Expandir todas»; grava as telas. Obra real: não publicar as capturas no repo.
Rodar com janela real (xvfb-run, QT_QPA_PLATFORM=xcb) ou offscreen."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, arquivo, saida, *titulos = sys.argv[1:]
    sys.path.insert(0, raiz)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo.arquivo import abrir
    from estructo_ui.janelas.emissao import JanelaListaEmissao
    from estructo_ui.janelas.emitir import JanelaEmitir
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    projeto = abrir(arquivo)
    ed = next(e for e in projeto.edificios if e.folhas)

    def medir(rotulo, fazer):
        t = time.perf_counter()
        r = fazer()
        app.processEvents()
        print(f"{rotulo}: {1000 * (time.perf_counter() - t):.0f} ms", flush=True)
        return r

    for classe, nome in ((JanelaListaEmissao, "lista"), (JanelaEmitir, "emitir")):
        def abrir_janela(classe=classe):
            j = classe(projeto, ed)
            j.resize(1280, 700)
            j.show()
            return j
        j = medir(f"{nome}: abrir com {len(ed.folhas)} folhas", abrir_janela)
        j.grab().save(os.path.join(saida, f"LF1-{nome}-recolhida.png"))
        for t in titulos or [ed.folhas[0].titulo]:
            f = next(f for f in ed.folhas if f.titulo == t)
            medir(f"{nome}: elementos de «{t}»", lambda f=f: j.tabela.definir_aberta(f.id, True))
        j.grab().save(os.path.join(saida, f"LF1-{nome}-aberta.png"))
        medir(f"{nome}: expandir todas", j.tabela.botao_todas.click)
        j.close()
    print("documentos ainda não montados:", ed.documentos.pendentes(), "de", len(ed.documentos), flush=True)
