"""MET.15: diagrama momento × rotação da ligação metálica, com as faixas rígida, semirrígida e rotulada (NBR 8800:2024, 6.1.2). Só desenha a
`Rigidez` do domínio; a unidade do momento é a da tela."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo import unidades as un
from estructo_ui.janelas.curva_carga_flecha import passo_redondo
from estructo_ui.tema import CORES

MARGEM = (66, 16, 18, 42)                                   # esquerda, topo, direita e base, px


class DiagramaMomentoRotacao(QWidget):
    def __init__(self, unidade: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("diagramaMomentoRotacao")
        self.unidade, self.rigidez = unidade, None
        self.setMinimumHeight(190)

    def mostrar(self, rigidez) -> None:
        self.rigidez = rigidez
        self.setVisible(rigidez is not None)
        self.update()

    def pontos(self) -> list[tuple[float, float]]:
        """(mrad, momento na unidade da tela); giro contrário ao momento aparece como zero."""
        return [(max(1000 * g, 0.0), un.de_interna(m, "momento", self.unidade)) for g, m in self.rigidez.curva]

    def paintEvent(self, _evento) -> None:                  # noqa: N802 (Qt)
        if self.rigidez is None:
            return
        q, curva = self.rigidez, self.pontos()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_painel))
        e, t, d, b = MARGEM
        a = QRectF(e, t, max(self.width() - e - d, 10), max(self.height() - t - b, 10))
        limites = [un.de_interna(k, "momento", self.unidade) / 1000 for k in (q.rigida, q.rotulada)]                 # momento por mrad
        ymax = passo_redondo(1.1 * max(m for _, m in curva)) * 5
        xmax = passo_redondo(max(1.25 * max(g for g, _ in curva), 1.6 * ymax / limites[0])) * 5

        def ponto(x: float, y: float) -> QPointF:
            return QPointF(a.left() + x / xmax * a.width(), a.bottom() - y / ymax * a.height())

        def ponta(k: float) -> tuple[float, float]:
            return (ymax / k, ymax) if k * xmax > ymax else (xmax, k * xmax)
        fonte = QFont(self.font())
        fonte.setPointSizeF(9)
        p.setFont(fonte)
        p.setPen(Qt.PenStyle.NoPen)
        faixa = QColor(CORES.petroleo)
        faixa.setAlpha(22)
        p.setBrush(faixa)                                                   # a faixa semirrígida, entre os dois limites
        cima, baixo = (ponta(k) for k in limites)
        canto = [ponto(xmax, ymax)] if cima[0] < xmax and baixo[1] < ymax else []
        p.drawPolygon(QPolygonF([ponto(0, 0), ponto(*cima), *canto, ponto(*baixo)]))
        grade, texto = QPen(QColor(CORES.borda), 1), QPen(QColor(CORES.texto_secundario))
        casas = lambda v: 0 if v >= 10 else 1 if v >= 1 else 2  # noqa: E731
        for k in range(6):
            x, y = a.left() + k / 5 * a.width(), a.bottom() - k / 5 * a.height()
            p.setPen(grade)
            p.drawLine(QPointF(x, a.top()), QPointF(x, a.bottom()))
            p.drawLine(QPointF(a.left(), y), QPointF(a.right(), y))
            p.setPen(texto)
            p.drawText(QRectF(x - 30, a.bottom() + 4, 60, 16), Qt.AlignmentFlag.AlignCenter, un.formatar_numero(xmax * k / 5, casas(xmax)))
            p.drawText(QRectF(a.left() - 58, y - 8, 52, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, un.formatar_numero(ymax * k / 5, casas(ymax)))
        p.drawText(QRectF(a.left(), a.bottom() + 22, a.width(), 16), Qt.AlignmentFlag.AlignCenter, "Rotação da ligação (mrad)")
        p.save()
        p.translate(10, a.center().y())
        p.rotate(-90)
        p.drawText(QRectF(-a.height() / 2, -8, a.height(), 16), Qt.AlignmentFlag.AlignCenter, f"Momento ({self.unidade})")
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(CORES.texto_secundario), 1.4, Qt.PenStyle.DashLine))
        for fim in (cima, baixo):
            p.drawLine(ponto(0, 0), ponto(*fim))
        p.setPen(QPen(QColor(CORES.borda_forte), 1.2))
        p.drawRect(a)
        cam = QPainterPath(ponto(*curva[0]))
        for c in curva[1:]:
            cam.lineTo(ponto(*c))
        p.setPen(QPen(QColor(CORES.petroleo), 2.4))
        p.drawPath(cam)
        p.setBrush(QColor(CORES.petroleo))
        for c in curva[1:]:
            p.drawEllipse(ponto(*c), 3.0, 3.0)
        p.setPen(QPen(QColor(CORES.texto)))
        x, y = ponto(*cima).x(), ponto(*baixo).y()
        p.drawText(QRectF(x + 8, a.top() + 4, 200, 16), Qt.AlignmentFlag.AlignLeft, "limite de rígida")
        p.drawText(QRectF(a.right() - 206, y - 20, 200, 16), Qt.AlignmentFlag.AlignRight, "limite de rotulada")
        c = ponto(*curva[-1])
        p.drawText(QRectF(c.x() + 8, c.y() + 2, 140, 16), Qt.AlignmentFlag.AlignLeft, "esta ligação")
        p.end()
