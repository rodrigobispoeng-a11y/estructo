"""Mapa de isopletas clicável (D.2Q): contorno, divisas e isopletas do DXF, com o rótulo de cada isopleta.

Clique: marca o ponto e emite `pontoEscolhido(x, y)` em coordenadas do desenho; quem usa pede a sugestão ao
`MapaIsopletas`. Sem cálculo aqui.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from estructo.normas.isopletas import MapaIsopletas
from estructo_ui.tema import CORES

MARGEM = 12


class MapaIsopletasWidget(QWidget):
    pontoEscolhido = Signal(float, float)

    def __init__(self, mapa: MapaIsopletas, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("mapaIsopletas")
        self.mapa = mapa
        self.ponto: tuple[float, float] | None = None
        self.setMinimumSize(320, 300)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setToolTip("Clique no local da obra: o Estructo mostra as isopletas vizinhas e sugere a maior")

    # --- conversão desenho ↔ tela ---------------------------------------------------------
    def _escala(self) -> tuple[float, float, float]:
        x0, y0, x1, y1 = self.mapa.limites
        escala = min((self.width() - 2 * MARGEM) / (x1 - x0), (self.height() - 2 * MARGEM) / (y1 - y0))
        dx = (self.width() - escala * (x1 - x0)) / 2
        dy = (self.height() - escala * (y1 - y0)) / 2
        return escala, dx, dy

    def para_tela(self, p: tuple[float, float]) -> QPointF:
        x0, _, _, y1 = self.mapa.limites
        escala, dx, dy = self._escala()
        return QPointF(dx + (p[0] - x0) * escala, dy + (y1 - p[1]) * escala)

    def para_desenho(self, q: QPointF) -> tuple[float, float]:
        x0, _, _, y1 = self.mapa.limites
        escala, dx, dy = self._escala()
        return (x0 + (q.x() - dx) / escala, y1 - (q.y() - dy) / escala)

    def escolher(self, x: float, y: float) -> None:
        self.ponto = (x, y)
        self.update()
        self.pontoEscolhido.emit(x, y)

    # --- eventos ---------------------------------------------------------------------------
    def mousePressEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if evento.button() == Qt.MouseButton.LeftButton:
            self.escolher(*self.para_desenho(evento.position()))

    def paintEvent(self, _evento) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))

        def linha(pontos, caneta):
            p.setPen(caneta)
            for a, b in zip(pontos, pontos[1:]):
                p.drawLine(self.para_tela(a), self.para_tela(b))
        for d in self.mapa.divisas:
            linha(d, QPen(QColor(CORES.borda), 1))
        for c in self.mapa.contornos:
            linha(c, QPen(QColor(CORES.texto_secundario), 1.4))
        ocupados: list[QRectF] = []
        for iso in self.mapa.isopletas:
            linha(iso.pontos, QPen(QColor(CORES.petroleo), 1.6))
            p.setPen(QColor(CORES.petroleo))
            for ponta in (iso.pontos[0], iso.pontos[-1]):
                # pontas juntas (Sul): o rótulo procura um lugar livre em volta da ponta antes de desistir
                q = self.para_tela(ponta)
                for dx, dy in ((-14, -16), (-14, 2), (4, -7), (-32, -7)):
                    caixa = QRectF(q.x() + dx, q.y() + dy, 28, 14)
                    if not any(caixa.intersects(o) for o in ocupados):
                        ocupados.append(caixa)
                        p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, f"{iso.velocidade:.0f}")
                        break
        if self.ponto is not None:
            q = self.para_tela(self.ponto)
            p.setPen(QPen(QColor(CORES.vermelho), 2))
            p.drawEllipse(q, 5, 5)
            p.drawLine(QPointF(q.x() - 9, q.y()), QPointF(q.x() + 9, q.y()))
            p.drawLine(QPointF(q.x(), q.y() - 9), QPointF(q.x(), q.y() + 9))
        p.end()
