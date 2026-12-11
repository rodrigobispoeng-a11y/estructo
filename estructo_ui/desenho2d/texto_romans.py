"""Texto da tela na fonte Romans de traço único (pedido do Eng. Rodrigo de 16/11/2026: os textos dos desenhos em
Romans, como nos exemplos do escritório). É um QGraphicsSimpleTextItem: quem monta o desenho continua usando
`setFont`, `setBrush`, `text()` e `boundingRect()`; com a família «Romans» o item se desenha com os traços de
`estructo.desenho.fonte_romans`, e com outra família, como o Qt desenharia."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsSimpleTextItem

from estructo.desenho.fonte_romans import NOME_NA_TELA, largura_do_texto, tracos_do_texto


class TextoCad(QGraphicsSimpleTextItem):
    # traço impresso (pedido de 21/11/2026 23h, plotagem): (espessura, altura das letras) em mm de papel; None = 1 px
    espessura_papel: tuple[float, float] | None = None

    def _romans(self) -> bool:
        return self.font().family() == NOME_NA_TELA

    def _medidas(self) -> tuple[float, float, float]:
        """(altura das maiúsculas, linha de base, altura da linha) em unidades do item, da fonte do item."""
        fm = QFontMetricsF(self.font())
        return fm.capHeight(), fm.ascent(), fm.height()

    def linha_de_base(self) -> float:
        """y da linha de base da última linha, em unidades do item (Romans: onde os traços se apoiam; outras fontes:
        a altura da caixa, como antes)."""
        if not self._romans():
            return super().boundingRect().height()
        _cap, base, alt = self._medidas()
        return base + (len(self.text().split("\n") or [""]) - 1) * alt

    _caixa_guardada: tuple | None = None

    def boundingRect(self) -> QRectF:
        # MS.4 (11/12/2026, modelador sem travar): o Qt pede a caixa várias vezes por item (índice da cena, pintura,
        # tirar da cena); a conta da largura pelos traços (~60 µs) fica guardada no item pelo texto e pela fonte
        texto, fonte = self.text(), self.font()
        guardada = self._caixa_guardada
        if guardada is not None and guardada[0] == texto and guardada[1] == fonte:
            return QRectF(guardada[2])
        if fonte.family() != NOME_NA_TELA:
            caixa = super().boundingRect()
        else:
            cap, _base, alt = self._medidas()
            linhas = texto.split("\n") or [""]
            caixa = QRectF(0.0, 0.0, max(largura_do_texto(l, cap) for l in linhas), alt * len(linhas))
        self._caixa_guardada = (texto, QFont(fonte), QRectF(caixa))
        return caixa

    def shape(self) -> QPainterPath:
        if not self._romans():
            return super().shape()
        p = QPainterPath()
        p.addRect(self.boundingRect())
        return p

    def paint(self, painter, option, widget=None) -> None:
        if not self._romans():
            super().paint(painter, option, widget)
            return
        cap, base, alt = self._medidas()
        if self.espessura_papel is not None:          # a espessura segue a altura das letras, como no papel
            esp, alt_mm = self.espessura_papel
            caneta = QPen(self.brush().color(), cap * esp / alt_mm)
        else:
            caneta = QPen(self.brush().color(), 0)
            caneta.setCosmetic(True)
        caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
        caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(caneta)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        linhas = self.text().split("\n")
        largura = max(largura_do_texto(l, cap) for l in linhas) if getattr(self, "centrar_linhas", False) else 0.0
        for i, linha in enumerate(linhas):
            y0 = base + i * alt
            polis, larg = tracos_do_texto(linha, cap)
            dx = (largura - larg) / 2 if largura else 0.0      # tag do ferro: linhas centradas (23/11/2026)
            for pl in polis:
                if len(pl) < 2:
                    continue
                painter.drawPolyline([QPointF(dx + x, y0 - y) for x, y in pl])
