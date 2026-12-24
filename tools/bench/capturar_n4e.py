"""N.4e: captura da janela dos objetos paramétricos com um objeto guardado no projeto.

capturar_n4e.py <raiz do repo> <arquivo .png de saída>   (QT_QPA_PLATFORM=offscreen serve)"""
import os
import sys
import tempfile

if __name__ == "__main__":
    raiz, saida = sys.argv[1:3]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import Obra, Projeto
    from estructo_ui import volumetria_parametricos as vp
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    j = vp.JanelaParametricos(os.path.join(tempfile.mkdtemp(), vp.NOME_ARQUIVO), projeto=Projeto(obra=Obra("Exemplo")),
                              executar=lambda c: c.redo())
    for nome in ("Guarda-corpo", "Mesa"):
        j.selecionar(nome, vp.ORIGEM_EXEMPLO)
        j.copiar_para(vp.ORIGEM_PROJETO)
    j.show()
    app.processEvents()
    j.grab().save(saida)
