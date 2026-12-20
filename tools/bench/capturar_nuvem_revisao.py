"""Nuvem de revisão no formato do BricsCAD (Eng. Rodrigo, 20/12/2026): captura da nuvem na folha emitida (PDF da R01)
e na planta (o caminho da tela), para comparar antes e depois.

capturar_nuvem_revisao.py <raiz do repo> <pasta de saída>
Grava nuvem-folha.png (recorte do PDF em volta da nuvem) e nuvem-tela.png (a nuvem da planta, 4 × 2 m a 1:50)."""
import os
import subprocess
import sys

if __name__ == "__main__":
    raiz, saida = sys.argv[1:3]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QTransform
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])

    from estructo.desenho import saida_folha as sf
    from estructo.modelo import emissao as em
    from tests.test_fluxo_emissao_p7p import _projeto
    projeto, e, folha = _projeto()
    em.emitir(folha, "01/11/2026")
    em.registrar_alteracao(folha, em.DETALHAMENTO, "Bloco", "B1")
    em.emitir(folha, "02/11/2026")
    (nuvem,) = sf.nuvens_da_revisao(e, folha)
    pdf = os.path.join(saida, "folha.pdf")
    sf.exportar_pdf(projeto, e, folha, pdf)
    dpi = 300
    subprocess.run(["pdftoppm", "-png", "-r", str(dpi), "-singlefile", pdf, os.path.join(saida, "folha")], check=True)
    from PIL import Image
    im = Image.open(os.path.join(saida, "folha.png"))
    k = dpi / 25.4
    x0, y0, x1, y1 = nuvem.caixa
    m = 12.0
    h = im.height
    im.crop((int((x0 - m) * k), int(h - (y1 + m) * k), int((x1 + m) * k), int(h - (y0 - m) * k))).save(
        os.path.join(saida, "nuvem-folha.png"))

    from estructo_ui.desenho2d.anotacoes import NUVEM_MM, AnotacoesNucleo
    caminho = QPainterPath()
    escala = 50.0
    arco = NUVEM_MM["arco"] * escala / 1000.0
    AnotacoesNucleo._caminho_nuvem(caminho, (0.0, 0.0), (4.0, 2.0), arco)
    img = QImage(1400, 800, QImage.Format.Format_RGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setTransform(QTransform(300, 0, 0, -300, 100, 700))        # 300 px por metro, y para cima
    cor = QColor("#D00000")
    p.setPen(QPen(cor, 0.25 * escala / 1000.0))
    novo = caminho.fillRule() == Qt.FillRule.WindingFill and not caminho.isEmpty() and len(
        caminho.toSubpathPolygons()) > 1
    p.setBrush(cor if novo else Qt.BrushStyle.NoBrush)
    p.drawPath(caminho)
    p.end()
    img.save(os.path.join(saida, "nuvem-tela.png"))
    print("ok", nuvem.caixa)
