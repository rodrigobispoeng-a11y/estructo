"""Capturas dos estilos de exibição do 3D (25/12/2026): o galpão com ligações nos cinco estilos, o menu e o edifício de concreto.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1700x950x24" python tools/bench/capturar_estilos_3d.py <pasta de saída>"""
from __future__ import annotations

import os
import sys

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    saida = os.path.abspath(sys.argv[1])
    os.makedirs(saida, exist_ok=True)
    sys.path[:0] = [raiz, os.path.join(raiz, "tests")]
    os.chdir(raiz)
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QPainter
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_macros_de_ligacao_met28 import fazer, galpao

    from estructo.estilo3d import EXIBICOES
    from estructo.modelo import arquivo
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.janela import JanelaVista3D
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    TECLAS = dict(zip(EXIBICOES, (Qt.Key.Key_F1, Qt.Key.Key_F2, Qt.Key.Key_F3, Qt.Key.Key_F4, Qt.Key.Key_F5)))

    def abrir(edificio):
        j = JanelaVista3D(edificio)
        j.resize(1600, 860)
        j.show()
        j.activateWindow()
        QTest.qWait(900)
        return j

    def perto(j, alvo, zoom) -> None:
        camera = j.vista.renderer.ren.GetActiveCamera()
        antes, posicao = camera.GetFocalPoint(), camera.GetPosition()
        camera.SetFocalPoint(*alvo)
        camera.SetPosition(*(p + a - b for p, a, b in zip(posicao, alvo, antes)))
        camera.Dolly(zoom)
        camera.SetParallelScale(camera.GetParallelScale() / zoom)
        j.vista.renderer.ren.ResetCameraClippingRange()

    def foto(j, nome, menu=None) -> None:
        j.vista.desenhar_agora()
        QTest.qWait(300)
        imagem = app.primaryScreen().grabWindow(0)
        if menu is not None:
            p = QPainter(imagem)
            p.drawPixmap(menu.mapToGlobal(QPoint(0, 0)), menu.grab())
            p.end()
        imagem.copy(j.frameGeometry()).save(os.path.join(saida, nome + ".png"))

    def nos_estilos(j, prefixo, chaves=tuple(EXIBICOES)) -> None:
        for chave in chaves:
            QTest.keyClick(j, TECLAS[chave], Qt.KeyboardModifier.ShiftModifier)
            assert j.vista.cena.exibicao == chave
            foto(j, f"{prefixo}-{list(EXIBICOES).index(chave) + 1}-{chave}")

    g = galpao()
    mez = g.mez
    fazer(g, lgm.BASE, *g.e.pilares, furos_graute="2")
    fazer(g, lgm.TOPO, mez.vigas[0], *g.e.pilares[:3])
    fazer(g, lgm.SIMPLES, mez.vigas[2], mez.vigas[0])
    fazer(g, lgm.TALAS, mez.vigas[1], posicao=1500.0)
    fazer(g, lgm.NO, g.p1, g.d1)
    j = abrir(g.e)
    nos_estilos(j, "galpao")
    perto(j, (0.0, 0.0, 0.5), 7.0)
    nos_estilos(j, "ligacao")
    QTest.keyClick(j, Qt.Key.Key_F3, Qt.KeyboardModifier.ShiftModifier)
    j.vista.selecionar([g.p1.id])
    foto(j, "ligacao-6-raio_x-pilar-selecionado")
    j.vista.selecionar([])
    j.vista.definir_exibicao("opaco")
    botao = j.botoes["exibicao"] if "exibicao" in getattr(j, "botoes", {}) else None
    if botao is not None:
        menu = botao.menu()
        menu.popup(botao.mapToGlobal(QPoint(0, botao.height())))
        QTest.qWait(300)
        foto(j, "menu", menu)
        menu.close()
    j.close()
    nos_estilos(abrir(arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO).edificios[0]), "concreto")
    os._exit(0)
