"""Texto da tela na fonte Romans de traço único (pedido do Eng. Rodrigo de 16/11/2026: os textos dos desenhos em
Romans, como nos exemplos do escritório). É um QGraphicsSimpleTextItem: quem monta o desenho continua usando
`setFont`, `setBrush`, `text()` e `boundingRect()`; com a família «Romans» o item se desenha com os traços de
`estructo.desenho.fonte_romans`, e com outra família, como o Qt desenharia."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsSimpleTextItem

from estructo.desenho.fonte_romans import NOME_NA_TELA, largura_do_texto, tracos_do_texto


# IU.F120 (15/12/2026, cortar o travamento depois dos comandos): os traços e as medidas de cada texto ficam guardados
# também fora do item, pelo texto, pela fonte (`QFont.key`) e pelo centrar. Item novo com o mesmo texto (a planta
# refeita depois de um comando, a miniatura do Início fora da tela) não refaz os traços: a 1ª pintura da miniatura do
# LAZER da OBRA-7 fazia os ~800 textos de novo (~80 ms de um passo só). Mesmos pontos, na mesma ordem.
_TRACOS: dict = {}
_MEDIDAS: dict = {}
_LIMITE_GUARDA = 20000


def _guardar(guarda: dict, chave, valor):
    if len(guarda) >= _LIMITE_GUARDA:
        guarda.clear()
    guarda[chave] = valor
    return valor


class TextoCad(QGraphicsSimpleTextItem):
    # traço impresso (pedido de 21/11/2026 23h, plotagem): (espessura, altura das letras) em mm de papel; None = 1 px
    espessura_papel: tuple[float, float] | None = None

    def _romans(self) -> bool:
        return self.font().family() == NOME_NA_TELA

    def _medidas(self) -> tuple[float, float, float]:
        """(altura das maiúsculas, linha de base, altura da linha) em unidades do item, da fonte do item."""
        fonte = self.font()
        chave = fonte.key()
        medidas = _MEDIDAS.get(chave)
        if medidas is None:
            fm = QFontMetricsF(fonte)
            medidas = _guardar(_MEDIDAS, chave, (fm.capHeight(), fm.ascent(), fm.height()))
        return medidas

    def linha_de_base(self) -> float:
        """y da linha de base da última linha, em unidades do item (Romans: onde os traços se apoiam; outras fontes:
        a altura da caixa, como antes)."""
        if not self._romans():
            return super().boundingRect().height()
        _cap, base, alt = self._medidas()
        return base + (len(self.text().split("\n") or [""]) - 1) * alt

    def caixa_das_letras(self) -> QRectF:
        """IU.F88 (14/12/2026): a caixa justa das letras (Romans: da altura das maiúsculas até a linha de base de cada
        linha), para a caixa tracejada do título enquadrar o que se vê; outras fontes: a caixa do item."""
        if not self._romans():
            return self.boundingRect()
        cap, base, _alt = self._medidas()
        largura = self.boundingRect().width()
        return QRectF(0.0, base - cap, largura, self.linha_de_base() - base + cap)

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

    # IU.F91 (14/12/2026, cortar os tempos do modelador): o que a pintura lê fica guardado no item até o texto ou a
    # fonte mudarem (`setText`/`setFont`, só chamados pelo Python): a pintura depois de um comando passa por ~600
    # textos da OBRA-7 e cada um refazia a fonte, as medidas, a conferência dos traços e a caneta. Mesmos traços, mesma
    # caneta, na mesma ordem.
    _pintura: tuple | None = None
    _caneta_guardada: tuple | None = None

    def setText(self, texto) -> None:  # noqa: N802 (nome do Qt)
        self._pintura = None
        super().setText(texto)

    def setFont(self, fonte) -> None:  # noqa: N802 (nome do Qt)
        self._pintura = None
        super().setFont(fonte)

    def _da_pintura(self) -> tuple:
        centrar = getattr(self, "centrar_linhas", False)
        p = self._pintura
        if p is None or p[0] != centrar:
            if not self._romans():
                p = (centrar, False)
            else:
                cap, base, alt = self._medidas()
                p = (centrar, True, cap, self._tracos(cap, base, alt))
            self._pintura = p
        return p

    def paint(self, painter, option, widget=None) -> None:
        p = self._da_pintura()
        if not p[1]:
            super().paint(painter, option, widget)
            return
        cap = p[2]
        chave = (self.brush().color().rgba(), self.espessura_papel, cap)
        guardada = self._caneta_guardada
        if guardada is not None and guardada[0] == chave:
            caneta = guardada[1]
        else:
            if self.espessura_papel is not None:          # a espessura segue a altura das letras, como no papel
                esp, alt_mm = self.espessura_papel
                caneta = QPen(self.brush().color(), cap * esp / alt_mm)
            else:
                caneta = QPen(self.brush().color(), 0)
                caneta.setCosmetic(True)
            caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
            caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            self._caneta_guardada = (chave, caneta)
        painter.setPen(caneta)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for poligono in p[3]:
            painter.drawPolyline(poligono)

    _tracos_guardados: tuple | None = None

    def _tracos(self, cap: float, base: float, alt: float) -> list:
        """Os traços do texto em polígonos do item. MS.4 (11/12/2026, modelador sem travar): guardados no item pelo
        texto, pela fonte e pelo centrar; a prévia do lançamento repinta a planta a cada movimento do mouse e os
        ~800 textos da OBRA-7 refaziam os traços (e cada ponto) toda vez. Os mesmos pontos, na mesma ordem."""
        centrar = getattr(self, "centrar_linhas", False)
        texto, fonte = self.text(), self.font()
        guardado = self._tracos_guardados
        if guardado is not None and guardado[0] == texto and guardado[1] == fonte and guardado[2] == centrar:
            return guardado[3]
        chave = (texto, fonte.key(), centrar, cap, base, alt)
        saida = _TRACOS.get(chave)
        if saida is None:
            saida = _guardar(_TRACOS, chave, self._tracos_do_texto(texto, centrar, cap, base, alt))
        self._tracos_guardados = (texto, QFont(fonte), centrar, saida)
        return saida

    @staticmethod
    def _tracos_do_texto(texto: str, centrar: bool, cap: float, base: float, alt: float) -> list:
        linhas = texto.split("\n")
        largura = max(largura_do_texto(l, cap) for l in linhas) if centrar else 0.0
        saida = []
        for i, linha in enumerate(linhas):
            y0 = base + i * alt
            polis, larg = tracos_do_texto(linha, cap)
            dx = (largura - larg) / 2 if largura else 0.0      # tag do ferro: linhas centradas (23/11/2026)
            for pl in polis:
                if len(pl) < 2:
                    continue
                saida.append(QPolygonF([QPointF(dx + x, y0 - y) for x, y in pl]))
        return saida
