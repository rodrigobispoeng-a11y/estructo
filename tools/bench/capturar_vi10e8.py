"""VI.10e8: os detalhes dos lances com o patamar que só eles sustentam, de um projeto, em PNG e DXF.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_vi10e8.py <projeto.estr> <pasta de saída> [pavimento...]"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import escada_com_patamar as ecp
    from estructo.cargas.somatorios import escada_na_area_inclinada
    from estructo.desenho import colisao_textos as ct
    from estructo.desenho import dxf_documento as dx
    from estructo.modelo import arquivo
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    app = QApplication([])
    projeto, saida, *quais = sys.argv[1:]
    os.makedirs(saida, exist_ok=True)
    aberto = arquivo.abrir(projeto)
    for ed in aberto.edificios:
        inclinada = escada_na_area_inclinada(aberto, ed)
        feitos, sem = ecp.conjuntos(ed)
        for pav, laje, motivo in sem:
            print(pav.nome, laje.nome, "sem armadura:", motivo)
        for c in feitos:
            if quais and c.pavimento.nome not in quais:
                continue
            doc, avisos = ecp.documento(ed, c, inclinada)
            print(c.pavimento.nome, c.nome, *avisos, sep="\n  ")
            if doc is None:
                continue
            print("  colisões de textos:", *ct.colisoes(doc))
            alvo = os.path.join(saida, f"VI10e8-{c.pavimento.nome}-{c.laje.nome}")
            dx.exportar(doc, alvo + ".dxf")
            vista = VistaDocumento(doc)
            app.processEvents()
            r0 = vista.cena.itemsBoundingRect()
            r0.adjust(-0.15, -0.15, 0.15, 0.15)
            esc = 1000 / doc.escala * 6                                     # 6 pixels por mm de papel
            img = QImage(int(r0.width() * esc), int(r0.height() * esc), QImage.Format.Format_RGB32)
            img.fill(QColor("#111827"))
            q = QPainter(img)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            q.translate(0, img.height())
            q.scale(1, -1)
            vista.cena.render(q, QRectF(img.rect()), r0)
            q.end()
            img.save(alvo + ".png")
            vista.close()
