"""AS.9z: capturas e GIF do plano de trabalho pela face de uma peça e do que se desenha preso nele.

QT_SCALE_FACTOR=1.5 xvfb-run -a -s "-screen 0 2600x1600x24" python tools/bench/capturar_as9z.py <pasta de saída>"""
import math
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    from tools.bench.capturar_met20h import galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    projeto, ed = galpao()
    j = JanelaPrincipal()
    j.definir_projeto(projeto)
    w = j.abrir_vista_de_trabalho()
    w.resize(1640, 940)
    w.show()
    w.abrir_3d()
    w.caixa_nomes.setChecked(False)
    QTest.qWait(300)
    quadros = []

    def foto(nome, ms=1600, guardar=True):
        QTest.qWait(200)
        im = w.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        if guardar:
            im.save(os.path.join(saida, f"AS.9z-{nome}.png"))
        q = Image.frombuffer("RGB", (im.width(), im.height()), im.constBits(), "raw", "RGB", im.bytesPerLine(), 1)
        quadros.append((q.resize((1230, round(1230 * im.height() / im.width())), Image.Resampling.LANCZOS), ms))
    foto("inicio", guardar=False)
    w.usar(qd.PLANO_FACE)
    pilar = next(p for p in ed.pilares if p.nome == "P3")
    alvo = (pilar.x, pilar.y, 5.0)
    q3 = w.quadro_3d
    c = q3._camera()  # noqa: SLF001
    c.giro, c.altura, c.alvo, c.escala = math.radians(-25.0), math.radians(14.0), alvo, 150.0
    q3.mostrar_cargas = q3.mostrar_nos = q3.mostrar_rotulos = False
    q3.update()
    QTest.qWait(200)
    meio = next(m for dx in range(-40, 41) if (m := (q3._t(alvo).x() + dx, q3._t(alvo).y()))  # noqa: SLF001
                and (fa := q3.faces.sob(c, m)) is not None and fa.nome == "P3" and abs(fa.vista.normal[0]) > 0.9)
    onde = QPointF(*meio)
    q3.apontar(onde)
    foto("face-apontada")
    QTest.mouseClick(q3, Qt.MouseButton.LeftButton, pos=onde.toPoint())
    foto("plano-aberto")
    q = w.quadro
    x0, y0, x1, y1 = q.conteudo.caixa
    a, b = (x0 + 0.3 * (x1 - x0), y0 + 0.25 * (y1 - y0)), (x0 + 0.62 * (x1 - x0), y0 + 0.7 * (y1 - y0))
    QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=q.na_tela(a).toPoint())
    for t in (0.35, 0.7, 1.0):
        q.apontar(q.na_tela(tuple(m + t * (n - m) for m, n in zip(a, b))))
        foto("traco", 350, t == 1.0)
    QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=q.na_tela(b).toPoint())
    q.largar_traco()
    foto("lancada", 1400)
    nova = ed.barras_metalicas[-1]
    print(nova.nome, [round(w.vista.no_plano(p)[2], 6) for p in (nova.inicio, nova.fim)], w.vista)
    w.usar(qd.SELECIONAR)
    w.abrir_3d()
    w.definir_selecao({nova.id})
    c = q3._camera()  # noqa: SLF001
    c.giro, c.altura, c.alvo, c.escala = math.radians(-35.0), math.radians(20.0), tuple((m + n) / 2 for m, n in zip(nova.inicio, nova.fim)), 70.0
    q3.mostrar_cargas = q3.mostrar_nos = q3.mostrar_rotulos = False
    q3.update()
    foto("de-volta-no-3d", 2600)
    primeiro, *resto = [q for q, _ms in quadros]
    primeiro.save(os.path.join(saida, "AS.9z-plano-pela-face.gif"), save_all=True, append_images=resto, duration=[ms for _q, ms in quadros], loop=0)
    sys.stdout.flush()
    os._exit(0)
