"""MET.35c: capturas e GIF da escolha das barras que não recebem a carga em plano, no galpão da MET.35 com contraventamento na cobertura.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met35c.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import cargas_3d as c3
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.quadro3d import EDITAR_CARGA
    from tools.bench.capturar_met35 import galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1600, 900)
    j.show()
    projeto, ed = galpao()
    for k, (a, b) in enumerate((((0.0, 6.0, 7.2), (6.0, 12.0, 6.0)), ((6.0, 6.0, 7.2), (0.0, 12.0, 6.0)))):
        ed.barras_metalicas.append(bm.BarraMetalica(f"CV{k + 1}", inicio=a, fim=b, perfil='L 2.1/2" × 1/4"', funcao="Contraventamento",
                                                    articulada_inicio=True, articulada_fim=True))
    agua = [(0.0, 6.0, 7.2), (12.0, 6.0, 7.2), (12.0, 12.0, 6.0), (0.0, 12.0, 6.0)]
    ed.cargas_de_plano.append(c3.CargaDePlano("CP1", pontos=c3.orientado(agua), valor=0.75, natureza="Variável"))
    j.definir_projeto(projeto)
    quadros = []

    def girar(n=12):
        for _ in range(n):
            app.processEvents()
    janela = j.abrir_cargas_na_estrutura(EDITAR_CARGA)
    janela.resize(1500, 880)
    girar()
    janela.quadro_3d.olhar(-60.0, 38.0)
    janela.quadro_3d.enquadrar()
    q, painel = janela.quadro_3d, janela.painel_cargas
    janela.filtro_de_casos.mostrar("Permanente|PP", False)
    janela.quadro_3d.mostrar_nomes = False

    def quadro(cursor=None, vezes=1):
        girar()
        tela = janela.grab()
        if cursor is not None:
            p = QPainter(tela)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#C0392B"), 3))
            p.drawEllipse(QPointF(cursor), 13, 13)
            p.end()
        quadros.extend([tela] * vezes)
        return tela

    def clicar(ponto):
        t = QPoint(*(round(v) for v in q._camera().na_tela(ponto)))  # noqa: SLF001
        quadro(q.mapTo(janela, t), 2)
        QTest.mouseClick(q, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, t)
        quadro(q.mapTo(janela, t), 2)

    def foto(nome):
        quadro(vezes=2).save(os.path.join(saida, f"MET.35c-{nome}.png"))
        print(nome, "|", janela.statusBar().currentMessage(), "|", painel.quem_recebe.text())
    janela.editar_carga("Plano", ed.cargas_de_plano[0].id)
    foto("1-contraventamento-de-fora")
    painel.botao_fora.click()
    clicar((1.2, 9.0, 6.6))
    clicar((9.0, 9.0, 6.6))
    foto("2-tercas-tiradas")
    clicar((1.2, 9.0, 6.6))
    foto("3-uma-de-volta")
    from PIL import Image
    imagens = []
    for tela in quadros:
        m = tela.toImage().convertToFormat(tela.toImage().Format.Format_RGB888)
        imagens.append(Image.frombytes("RGB", (m.width(), m.height()), bytes(m.constBits()), "raw", "RGB", m.bytesPerLine()).resize(
            (1100, round(1100 * m.height() / m.width())), Image.Resampling.LANCZOS))
    imagens[0].save(os.path.join(saida, "MET.35c-uso.gif"), save_all=True, append_images=imagens[1:], duration=700, loop=0)
