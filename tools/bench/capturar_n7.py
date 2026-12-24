"""N.7: captura da janela dos objetos paramétricos com uma treliça de cobertura e quadro com todas as tipologias.

capturar_n7.py <raiz do repo> <arquivo .png de saída> [nome da treliça] [vão] [reais]
Sem o nome, desenha o quadro das tipologias. Com o vão, a janela é a que abre depois dos dois apoios clicados;
com "reais" no fim, usa os perfis do catálogo (N.8)."""
import os
import sys
import tempfile

if __name__ == "__main__":
    raiz, saida = sys.argv[1:3]
    sys.path.insert(0, raiz)
    saida = os.path.abspath(saida)
    os.chdir(raiz)
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QComboBox, QGridLayout, QLabel, QWidget
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import parametricos as pm
    from estructo.modelo import trelicas_cobertura as tc
    from estructo_ui import volumetria_parametricos as vp
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    if len(sys.argv) > 3:
        j = vp.JanelaParametricos(os.path.join(tempfile.mkdtemp(), vp.NOME_ARQUIVO),
                                  pontos=((0.0, 0.0), (float(sys.argv[4]), 0.0)) if len(sys.argv) > 4 else None)
        assert j.selecionar(sys.argv[3])
        if sys.argv[-1] == "reais":
            j.findChild(QComboBox, "lista_geometria").setCurrentText("Perfis reais")
    else:
        j = QWidget()
        grade = QGridLayout(j)
        for k, d in enumerate(tc.definicoes()):
            titulo = QLabel(d.nome)
            titulo.setAlignment(Qt.AlignCenter)
            previa = vp.PreviaParametrico()
            previa.mostrar(pm.instanciar(d), True)
            grade.addWidget(titulo, 2 * (k // 3), k % 3)
            grade.addWidget(previa, 2 * (k // 3) + 1, k % 3)
        j.resize(1500, 1250)
    j.show()
    app.processEvents()
    j.grab().save(saida)
