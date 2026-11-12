"""Grips do núcleo 2D (P.1d2, ADR-0007): os quadradinhos de tela que pegam um ponto do objeto selecionado.

O núcleo desenha os grips, diz qual o clique pega e faz o brilho do grip sob o mouse. O que cada grip move (vértice,
título, dimensão, corte) é da aplicação, que guarda os seus grips e passa as listas ao núcleo. Regras da planta desde
a J.1 e os pedidos de 11/11/2026:
- o grip tem `GRIP_PX` de lado na tela, fora da escala (ItemIgnoresTransformations);
- o clique pega se cair a até `GRIP_PX / 2 + 2` px do centro, nas duas direções;
- grips vizinhos podem se sobrepor na tela: vale o mais perto no modelo;
- o grip sob o mouse brilha (maior e claro, 19h34): é o que o clique vai pegar.
"""
from __future__ import annotations

import math

from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QGraphicsItem, QGraphicsRectItem

GRIP_PX = 9                    # lado do grip do título da viga (px de tela)
FOLGA_GRIP_PX = GRIP_PX / 2 + 2
ESCALA_BRILHO = 1.5


def remover_itens(cena, itens) -> None:
    for g in itens:
        if g.scene() is not None:
            cena.removeItem(g)


class GripsNucleo:
    """Mistura da vista base: precisa de `self.cena`, `self.canvas` e `self._modelo_no_pixel`."""

    _grip_brilhando = None

    def criar_grips(self, pontos, cor: str, lado: float = GRIP_PX - 2, z: float = 0.0) -> list:
        """Um quadrado cheio por ponto (m), com o índice do ponto em data(2). O lado padrão é menor que o grip do
        título, para não confundir."""
        caneta = QPen(QColor(cor), 1.2)
        caneta.setCosmetic(True)
        itens = []
        for k, (x, y) in enumerate(pontos):
            g = QGraphicsRectItem(-lado / 2, -lado / 2, lado, lado)
            g.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
            g.setZValue(z)
            g.setData(1, "grip")
            g.setData(2, k)
            g.setPen(caneta)
            g.setBrush(QColor(cor))
            g.setPos(x, y)
            self.cena.addItem(g)
            itens.append(g)
        return itens

    def no_grip_item(self, grip, pos) -> bool:
        """O clique em `pos` (px do canvas) cai no grip visível?"""
        if not grip.isVisible():
            return False
        p = self.canvas.mapFromScene(grip.pos())
        return abs(pos.x() - p.x()) <= FOLGA_GRIP_PX and abs(pos.y() - p.y()) <= FOLGA_GRIP_PX

    def indice_do_grip(self, pos, grips) -> int | None:
        """data(2) do grip que o clique pega; entre grips sobrepostos na tela, o mais perto no modelo."""
        perto = []
        m = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        for g in grips:
            p = self.canvas.mapFromScene(g.pos())
            if abs(pos.x() - p.x()) <= FOLGA_GRIP_PX and abs(pos.y() - p.y()) <= FOLGA_GRIP_PX:
                perto.append((math.hypot(m[0] - g.pos().x(), m[1] - g.pos().y()), int(g.data(2))))
        return min(perto)[1] if perto else None

    def grip_sob_cursor(self, pos, grips):
        """O grip mais perto do cursor (distância de tela, no maior eixo) dentro da folga, ou None."""
        alvo, melhor = None, math.inf
        for g in grips:
            p = self.canvas.mapFromScene(g.scenePos())
            d = max(abs(pos.x() - p.x()), abs(pos.y() - p.y()))
            if d <= FOLGA_GRIP_PX and d < melhor:
                alvo, melhor = g, d
        return alvo

    def brilhar_grip(self, alvo) -> None:
        """O grip `alvo` brilha (maior e branco) e o anterior volta ao normal; None apaga o brilho."""
        anterior = self._grip_brilhando
        if anterior is alvo:
            return
        import shiboken6
        if anterior is not None and shiboken6.isValid(anterior) and anterior.scene() is not None:
            anterior.setScale(1.0)
            anterior.setBrush(anterior.data(9) if anterior.data(9) is not None else anterior.brush())
        self._grip_brilhando = alvo
        if alvo is not None:
            alvo.setData(9, alvo.brush())
            alvo.setScale(ESCALA_BRILHO)
            alvo.setBrush(QColor("#FFFFFF"))
