"""Seleção do núcleo 2D (P.1b, ADR-0007): clique com raio, caixa de janela e de cruzamento, sem saber o que é cada
item. A aplicação diz qual identificador um item escolhe (`ident_de`) e quais itens entram na caixa.

Regras (as da planta desde a J.1 e os pedidos de 11/11/2026):
- clique: o item de cima no pixel; senão o mais perto num raio de pixels, pela distância ao traço (empate: o de cima);
- caixa da esquerda para a direita (janela): só o que fica 100 % dentro; da direita para a esquerda (cruzamento): o
  que a caixa toca. O traço aberto conta como traço, não como o polígono que o Qt fecharia.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsPathItem, QGraphicsSimpleTextItem

from estructo.geometria import poligonos as pg
from estructo.geometria.snaps import _distancia_segmento
from estructo_ui.desenho2d.texto_romans import filhos_desenhados

RAIO_CLIQUE_PX = 5
ARRASTO_MINIMO_PX = 3          # menos que isso (distância de Manhattan) é clique, não caixa


def pai_do_item(item):
    """O item pai, ou None. Não chama parentItem() num item de topo: no PySide 6.12 essa chamada passa a posse do item
    de topo para o Python, e o item some da cena quando o objeto Python é coletado (o eixo da viga sumia depois do
    brilho de seleção passar por ele, pedido de 11/11/2026 08h59)."""
    return None if item.topLevelItem() is item else item.parentItem()


def descendentes(item) -> list:
    """Todos os itens abaixo de `item` (filhos, netos...)."""
    saida = []
    for filho in filhos_desenhados(item):           # IU.F138: sem o filho que pinta o texto
        saida += [filho, *descendentes(filho)]
    return saida


def caminho_cruza(caminho: QPainterPath, retangulo: QRectF) -> bool:
    """O traço (aberto ou fechado) toca o retângulo: um ponto dentro ou um segmento cruzando um lado. O intersects do
    Qt fecha os caminhos abertos (uma linha inclinada pegaria a caixa no triângulo que ela não desenha)."""
    if retangulo.contains(caminho.boundingRect()):
        return True
    cantos = [(retangulo.left(), retangulo.top()), (retangulo.right(), retangulo.top()),
              (retangulo.right(), retangulo.bottom()), (retangulo.left(), retangulo.bottom())]
    lados = list(zip(cantos, cantos[1:] + cantos[:1]))
    for poligono in caminho.toSubpathPolygons():
        pts = [(q.x(), q.y()) for q in poligono]
        if any(retangulo.contains(QPointF(*q)) for q in pts):
            return True
        for a, b in zip(pts, pts[1:]):
            if any(pg.segmentos_se_tocam(a, b, c, d) for c, d in lados):
                return True
    return False


def formas_dos_itens(itens, cena) -> list[QPainterPath]:
    """As formas (cena) das partes visíveis de um objeto desenhado: texto pelo retângulo dele, caminho pelo traço."""
    partes = [i for i in itens if i.isVisible() and i.scene() is cena]
    partes += [f for i in partes for f in descendentes(i) if f.isVisible()]
    formas = []
    for i in partes:
        if isinstance(i, QGraphicsSimpleTextItem):
            caminho = QPainterPath()
            caminho.addPolygon(i.mapToScene(i.boundingRect()))
            caminho.closeSubpath()
            formas.append(caminho)
        elif isinstance(i, QGraphicsPathItem) and not i.path().isEmpty():
            formas.append(i.mapToScene(i.path()))
    return formas


def pega_na_caixa(formas, retangulo: QRectF, janela: bool) -> bool:
    """Janela: a caixa contém a união das formas. Cruzamento: a caixa toca o traço de alguma delas."""
    if not formas:
        return False
    if janela:
        caixa = QRectF()
        for f in formas:
            caixa = caixa.united(f.boundingRect())
        return retangulo.contains(caixa)
    return any(caminho_cruza(f, retangulo) for f in formas)


def distancia_ao_traco(item, ponto) -> float:
    """Distância (m) do ponto ao traço da forma do item (só os segmentos; o preenchimento não conta como borda)."""
    caminho = item.sceneTransform().map(item.shape())
    melhor = math.inf
    for k in range(caminho.elementCount()):
        e = caminho.elementAt(k)
        if k + 1 < caminho.elementCount() and caminho.elementAt(k + 1).isLineTo():
            f = caminho.elementAt(k + 1)
            melhor = min(melhor, _distancia_segmento(ponto, (e.x, e.y), (f.x, f.y)))
    return melhor


class SelecaoNucleo:
    """Métodos de seleção da `VistaDesenho2D` (mistura): precisam de `self.canvas` e `self._modelo_no_pixel`."""

    def ident_no_pixel(self, pos, ident_de, raio_px: int = RAIO_CLIQUE_PX) -> str:
        """O identificador que o clique em `pos` escolhe: o item de cima no pixel com `ident_de(item)` não vazio;
        senão o mais perto do traço num raio de `raio_px`; "" se nada."""
        px, py = round(pos.x()), round(pos.y())
        no_pixel = [i for i in self.canvas.items(px, py) if ident_de(i)]     # de cima para baixo
        if no_pixel:
            return ident_de(no_pixel[0])
        r = raio_px
        ponto = self._modelo_no_pixel(px, py)
        candidatos = [i for i in self.canvas.items(QRect(px - r, py - r, 2 * r + 1, 2 * r + 1)) if ident_de(i)]
        if not candidatos:
            return ""
        return ident_de(min(candidatos, key=lambda i: (round(distancia_ao_traco(i, ponto), 9), -i.zValue())))

    def retangulo_da_caixa(self, inicio, pos) -> tuple[QRectF, bool]:
        """Retângulo (cena) entre o pixel inicial e o atual, e se é "janela" (arrasto para a direita)."""
        a = self.canvas.mapToScene(round(inicio.x()), round(inicio.y()))
        b = self.canvas.mapToScene(round(pos.x()), round(pos.y()))
        return QRectF(a, b).normalized(), pos.x() >= inicio.x()

    @staticmethod
    def pintar_caixa(item, retangulo: QRectF, janela: bool, cor: str) -> None:
        """Caixa de seleção: contínua na janela, tracejada no cruzamento, com fundo translúcido."""
        cor = QColor(cor)
        caneta = QPen(cor, 1.0, Qt.PenStyle.SolidLine if janela else Qt.PenStyle.DashLine)
        caneta.setCosmetic(True)
        fundo = QColor(cor)
        fundo.setAlpha(30)
        item.setPen(caneta)
        item.setBrush(fundo)
        item.setRect(retangulo)
        item.setVisible(True)

    @staticmethod
    def brilho_cheio(item, caminho: QPainterPath, z: float, cor: QColor) -> None:
        """Brilho de seleção preenchido (referência: "Brilho de seleção" do TQS V22): sem traço, a cor com o alfa dela."""
        item.setPen(QPen(Qt.PenStyle.NoPen))
        item.setBrush(QBrush(cor))
        item.setPath(caminho)
        item.setZValue(z)
        item.setVisible(True)

    @staticmethod
    def brilho_pontilhado(item, caminho: QPainterPath, z: float, cor: QColor) -> None:
        """Brilho de um texto ou título: retângulo tracejado, sem fundo (pedido de 11/11/2026 18h27). IU.F88 (14/12/2026,
        referência do TQS): traços longos (10 px, vão de 6 px), como a caixa do título no Modelador do TQS."""
        caneta = QPen(cor, 1.0)
        caneta.setDashPattern([10.0, 6.0])
        caneta.setCosmetic(True)
        item.setPen(caneta)
        item.setBrush(QBrush(Qt.BrushStyle.NoBrush))
        item.setPath(caminho)
        item.setZValue(z)
        item.setVisible(True)
