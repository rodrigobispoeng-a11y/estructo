"""K.9d3b: o detalhe das escadas especiais em PNG e DXF, sem a janela; com «janela», a janela com a aba «Armaduras».

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_k9d3.py <pasta de saída> [0 a 4...]
xvfb-run -s "-screen 0 1700x1100x24" python tools/bench/capturar_k9d3.py <pasta de saída> janela <tipo>"""
import os
import pickle
import sys
import tempfile

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    if sys.argv[2:3] == ["janela"]:
        from PySide6.QtWidgets import QApplication

        from estructo_ui.janelas.escadas_especiais import JanelaEscadasEspeciais
        from estructo_ui.tema.qt import aplicar_tema
        app = QApplication([])
        aplicar_tema(app)
        j = JanelaEscadasEspeciais(calcular_ao_abrir=False)
        j.show()
        j.escolher_tipo(sys.argv[3])
        assert j.dimensionar(), j.erro.text()
        for _ in range(30):
            app.processEvents()
        j.vista_detalhe.enquadrar()
        for _ in range(30):
            app.processEvents()
        j.screen().grabWindow(j.winId()).save(os.path.join(saida, f"K9d3-janela-{sys.argv[3].replace(' ', '-')}.png"))
        j.exportador.exportar_dxf(os.path.join(saida, "janela.dxf"))
        j.exportador.exportar_pdf(os.path.join(saida, "memorial.pdf"))
        j.close()
        sys.exit()
    quais = [int(x) for x in sys.argv[2:]]
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication

    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    app = QApplication([])
    from estructo.aplicacoes import escada_especial_armacao as ea
    from estructo.aplicacoes import escada_especial_desenho as des
    from estructo.desenho import colisao_textos as ct
    from estructo.desenho import dxf_documento as dx
    from estructo.escadas_especiais import analise as an
    from estructo.escadas_especiais import dimensionamento as di
    P = dict(largura=1.2, piso=.28, espelho=.17)
    ESCADAS = [an.EscadaEspecial("Helicoidal", espessura=.18, degraus=18, raio=2.0, **P),
               an.EscadaEspecial("Em L", espessura=.15, degraus=9, degraus_2=9, **P),
               an.EscadaEspecial("Em U", espessura=.15, degraus=9, degraus_2=9, patamar=1.2, vao_central=.2, **P),
               an.EscadaEspecial("Balanço", espessura=.12, degraus=16, viga_b=.2, viga_h=.4, **P),
               an.EscadaEspecial("Viga central", espessura=.12, degraus=16, viga_b=.2, viga_h=.4, **P)]
    for i, e in enumerate(ESCADAS):
        if quais and i not in quais:
            continue
        guardado = os.path.join(tempfile.gettempdir(), f"k9d3-{i}.pkl")      # o cálculo guardado entre rodadas do desenho
        if not os.path.exists(guardado):
            with open(guardado, "wb") as arq:
                pickle.dump(di.dimensionar(e), arq)
        with open(guardado, "rb") as arq:
            r = pickle.load(arq)
        doc = des.documento(ea.armar(r))
        print(e.tipo, len(doc.objetos), *ct.colisoes(doc), sep="\n  ")
        alvo = os.path.join(saida, f"K9d3-{e.tipo.replace(' ', '-')}")
        dx.exportar(doc, alvo + ".dxf")
        vista = VistaDocumento(doc)                                         # como a tela mostra
        app.processEvents()
        r0 = vista.cena.itemsBoundingRect()
        esc = 1000 / doc.escala * 6                                         # 6 pixels por mm de papel
        img = QImage(int(r0.width() * esc), int(r0.height() * esc), QImage.Format.Format_RGB32)
        img.fill(QColor("#111827"))
        q = QPainter(img)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.translate(0, img.height())                                        # y para cima, como no documento
        q.scale(1, -1)
        vista.cena.render(q, QRectF(img.rect()), r0)
        q.end()
        img.save(alvo + ".png")
        vista.close()
