"""MET.14l2g: a elevação e o corte do detalhe das travessas na tela, com as linhas do próprio `DocumentoDesenho` que vai para o DXF."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo.desenho.fonte_romans import largura_do_texto
from estructo_ui import tema

MARGEM = 14.0                                               # px


class CroquiTravessas(QWidget):
    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiTravessas")
        self.setMinimumHeight(260)
        self.documento = None

    def definir(self, documento) -> None:
        """`None`: as medidas não fecham um desenho."""
        self.documento = documento
        self.update()

    def _textos(self):
        m = self.documento.escala / 100                     # m do documento por cm de papel
        return [(a, largura_do_texto(a.texto, a.altura_texto) / 10 * m, a.altura_texto / 10 * m) for o in self.documento.objetos if (a := o.anotacao) is not None and a.tipo == "Texto"]

    def caixa(self) -> QRectF:
        xs, ys = [], []
        for o in self.documento.objetos:
            pontos, raio = (o.primitiva.pontos, o.primitiva.raio or 0.0) if o.primitiva is not None else (o.anotacao.pontos, 0.0)
            for x, y in pontos:
                xs += [x - raio, x + raio]
                ys += [y - raio, y + raio]
        for a, l, h in self._textos():
            (x, y), c, s = a.pontos[0], math.cos(a.angulo), math.sin(a.angulo)
            xs += [x + l * c, x - h * s]
            ys += [y + l * s, y + h * c]
        return QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = tema.tokens()
        if self.documento is None:
            p.setPen(QColor(t["texto"]))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sem desenho: confira as medidas")
            return
        b = self.caixa()
        k = min((self.width() - 2 * MARGEM) / b.width(), (self.height() - 2 * MARGEM) / b.height())
        x0, y0 = (self.width() - k * b.width()) / 2, (self.height() + k * b.height()) / 2
        em = lambda q: QPointF(x0 + k * (q[0] - b.left()), y0 - k * (q[1] - b.top()))  # noqa: E731
        traco = QPen(QColor(t["texto"]), 1.1)
        for o in self.documento.objetos:
            q = o.primitiva
            if q is None:
                if o.anotacao.tipo == "Hachura":
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(o.anotacao.cor or t["texto"]))
                    p.drawPolygon(QPolygonF([em(v) for v in o.anotacao.pontos]))
                continue
            p.setPen(traco)
            p.setBrush(Qt.BrushStyle.NoBrush)
            if q.tipo == "Círculo":
                p.drawEllipse(em(q.pontos[0]), k * q.raio, k * q.raio)
            elif q.fechada:
                p.drawPolygon(QPolygonF([em(v) for v in q.pontos]))
            else:
                p.drawPolyline(QPolygonF([em(v) for v in q.pontos]))
        p.setPen(QColor(t["texto"]))
        fonte = QFont(self.font())
        for a, l, h in self._textos():
            fonte.setPixelSize(max(1, round(1.35 * k * h)))
            p.setFont(fonte)
            p.save()
            p.translate(em(a.pontos[0]))
            p.rotate(-math.degrees(a.angulo))
            cabe = k * l / max(QFontMetricsF(fonte).horizontalAdvance(a.texto), 1e-6)                # a fonte da tela não é a do DXF: o texto fica na largura dele
            p.scale(min(cabe, 1.0), 1.0)
            p.drawText(QPointF(0, 0), a.texto)
            p.restore()
