"""Capturas do plano de corte pela face na janela 3D (22/12/2026), com o mouse e o teclado de verdade.

xvfb-run -a -s "-screen 0 1500x950x24" python tools/bench/capturar_planos_de_corte.py <pasta de saída>
(QT_QPA_PLATFORM=xcb). A barra do plano é colada por cima: o xvfb não compõe janelas nativas sobre o OpenGL."""
import os
import sys

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    saida = os.path.abspath(sys.argv[1])
    os.makedirs(saida, exist_ok=True)
    sys.path[:0] = [raiz, os.path.join(raiz, "tools")]
    os.chdir(raiz)
    import capturar
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QPainter
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    janela = capturar.criar("vista3d_trimble")
    janela.show()
    janela.activateWindow()
    QTest.qWait(1200)
    v = janela.vista
    area = v.area_desenho
    area.setFocus()
    nada = Qt.KeyboardModifier.NoModifier
    esq = Qt.MouseButton.LeftButton

    def q(x, y):
        return QPoint(round(x), round(area.height() - 1 - y))

    def foto(nome):
        QTest.qWait(300)
        v.desenhar_agora()
        QTest.qWait(200)
        img = app.primaryScreen().grabWindow(0)
        if v.barra_plano.isVisible():
            p = QPainter(img)
            p.drawPixmap(v.barra_plano.mapToGlobal(QPoint(0, 0)), v.barra_plano.grab())
            p.end()
        img.copy(janela.frameGeometry()).save(os.path.join(saida, nome + ".png"))

    def procurar(serve):
        for y in range(int(area.height() * .4), int(area.height() * .9), 9):
            for x in range(int(area.width() * .25), int(area.width() * .8), 9):
                achado = v._face_no_pixel(x, y)
                if achado and serve(achado):
                    return x, y
        raise SystemExit("face não encontrada")

    def arrastar(k, metros):
        p = v.planos_da_vista[k]
        a = v.pixel_do_ponto(p.ponto)
        b = v.pixel_do_ponto(tuple(p.ponto[i] + p.normal[i] * metros for i in range(3)))
        QTest.mousePress(area, esq, nada, q(*a))
        for i in range(1, 9):
            QTest.mouseMove(area, q(a[0] + (b[0] - a[0]) * i / 8, a[1] + (b[1] - a[1]) * i / 8))
            QTest.qWait(20)
        QTest.mouseRelease(area, esq, nada, q(*b))

    v.definir_corte_pela_face(True)
    x, y = procurar(lambda f: f[1][1] < -.95 and f[0][1] < 0.5)
    QTest.mouseMove(area, q(x, y))
    QTest.qWait(200)
    foto("1-tesoura-na-face")
    QTest.mouseClick(area, esq, nada, q(x, y))
    arrastar(0, 4.0)
    foto("2-plano-aceso-arrastado")
    QTest.keyClick(area, Qt.Key.Key_Escape)
    foto("3-concluido-so-a-tesoura")
    v.definir_corte_pela_face(True)
    QTest.mouseClick(area, esq, nada, q(*procurar(lambda f: f[1][2] > .95 and f[0][2] > 3)))
    foto("4-segundo-plano")
    print(v.planos_da_vista, flush=True)
    os._exit(0)
