"""AS.9z4: capturas e GIF da calha e da cumeeira criadas clicando nas águas da telha, num galpão de duas naves.

QT_SCALE_FACTOR=1.5 xvfb-run -a -s "-screen 0 2600x1600x24" python tools/bench/capturar_as9z4.py <pasta de saída>"""
import os
import sys


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_calha_entre_aguas_as9o import naves
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    projeto, ed, _tercas, _telha = naves(telha={"rincao": cj.SEM_CALHA, "aba": 0.0})
    j = JanelaPrincipal()
    j.resize(1640, 940)
    j.show()
    j.definir_projeto(projeto)
    QTest.qWait(800)
    w = j.abrir_vista_de_trabalho()
    w.resize(1640, 940)
    w.show()
    w.caixa_nomes.setChecked(False)
    quadros = []

    def foto(nome, ms=1600, guardar=True):
        QTest.qWait(200)
        im = w.screen().grabWindow(w.winId()).toImage().convertToFormat(QImage.Format.Format_RGB888)
        if guardar:
            im.save(os.path.join(saida, f"AS.9z4-{nome}.png"))
        q = Image.frombuffer("RGB", (im.width(), im.height()), im.constBits(), "raw", "RGB", im.bytesPerLine(), 1)
        quadros.append((q.resize((1230, round(1230 * im.height() / im.width())), Image.Resampling.LANCZOS), ms))
    q = w.quadro

    def criar(tipo, xs, nome):
        w.usar(tipo)
        foto(f"{nome}-aguas", 1500, False)
        for x in xs:
            QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=q.na_tela(w.vista.no_plano((x, 6.0, 0.0))[:2]).toPoint())
            foto(f"{nome}-escolhida", 1300, x == xs[-1])
        print(w.painel.resumo.text())
        w.aplicar_macro()
        foto(f"{nome}-criada", 1500, False)
    criar(cj.CALHAR, (9.0, 15.0), "calha-entre-aguas")
    criar(cj.CALHAR, (3.0,), "calha-do-beiral")
    criar(cj.RUFAR, (3.0, 9.0), "cumeeira")
    print([(c.nome, c.tipo) for c in ed.conjuntos_metalicos])
    w.hide()
    j.activateWindow()
    w = j
    QTest.qWait(1500)
    foto("no-3d", 2800)
    primeiro, *resto = [q for q, _ms in quadros]
    primeiro.save(os.path.join(saida, "AS.9z4-calha-e-cumeeira.gif"), save_all=True, append_images=resto, duration=[ms for _q, ms in quadros], loop=0)
    sys.stdout.flush()
    os._exit(0)
