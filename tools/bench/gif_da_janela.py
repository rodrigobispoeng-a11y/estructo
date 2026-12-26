"""Grava um GIF de uma janela do app, com legenda, para mostrar uma funcionalidade nova (pedido do Eng. Rodrigo de 26/12/2026). O 3D, que o `grab` não lê, vai
por cima. Usado pelos roteiros `capturar_*.py`:

    gif = Gif(app, janela, janela.vista)
    gif.quadro("Legenda", segundos)
    gif.salvar("saida.gif")
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter

FAIXA = 34                                                  # px da legenda, no tamanho do GIF


class Gif:
    def __init__(self, app, janela, vista=None, largura: int = 1100) -> None:
        self.app, self.janela, self.vista, self.largura = app, janela, vista, largura
        self.quadros: list[Image.Image] = []
        self.tempos: list[int] = []

    def quadro(self, legenda: str, segundos: float) -> None:
        for _ in range(4):
            self.app.processEvents()
        q = self.janela.grab().toImage()
        if self.vista is not None:
            p = QPainter(q)
            p.drawImage(self.vista.mapTo(self.janela, QPoint(0, 0)), self.vista.imagem())
            p.end()
        q = q.scaledToWidth(self.largura, Qt.TransformationMode.SmoothTransformation)
        tela = QImage(q.width(), q.height() + FAIXA, QImage.Format.Format_RGB888)
        tela.fill(QColor(32, 41, 45))
        p = QPainter(tela)
        p.drawImage(0, FAIXA, q)
        fonte = QFont(self.janela.font())
        fonte.setPixelSize(17)
        fonte.setBold(True)
        p.setFont(fonte)
        p.setPen(QColor(255, 255, 255))
        p.drawText(QRect(12, 0, q.width() - 24, FAIXA), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, legenda)
        p.end()
        self.quadros.append(Image.frombuffer("RGB", (tela.width(), tela.height()), bytes(tela.constBits()), "raw", "RGB", tela.bytesPerLine(), 1).copy())
        self.tempos.append(round(1000 * segundos))

    def salvar(self, caminho: str | Path) -> None:
        """Uma paleta só, tirada de quadros espalhados, para as cores não piscarem."""
        n = min(8, len(self.quadros))
        amostra = [self.quadros[round(k * (len(self.quadros) - 1) / max(n - 1, 1))] for k in range(n)]
        w, h = amostra[0].size
        folha = Image.new("RGB", (w // 2, h // 2 * n))
        for k, q in enumerate(amostra):
            folha.paste(q.resize((w // 2, h // 2)), (0, h // 2 * k))
        paleta = folha.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
        qs = [q.quantize(palette=paleta, dither=Image.Dither.NONE) for q in self.quadros]
        qs[0].save(caminho, save_all=True, append_images=qs[1:], duration=self.tempos, loop=0, optimize=False)
