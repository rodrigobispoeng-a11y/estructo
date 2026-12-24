"""P.12d2: desenho da seção do pilar com o arranjo verdadeiro de barras, cotas da caixa e eixos x e y do domínio.

Só desenha o que a `SecaoConcreto` entrega (contornos, furos e barras, em m e mm); nada é recalculado aqui.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo_ui.janelas.esquema_3d import ComEsquema3D
from estructo_ui.tema import CORES

MARGEM = 54


class DesenhoSecao(ComEsquema3D, QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("desenhoSecaoPilar")
        self.secao = None
        self.legenda = ""
        self.comprimento: float | None = None     # m, do lance: só no esquema em 3D
        self.setMinimumSize(260, 240)

    def mostrar(self, secao, legenda: str = "") -> None:
        self.secao = secao
        self.legenda = legenda
        self.update()

    def _caixa(self):
        pts = [p for c in self.secao.contornos for p in c]
        xs, ys = [float(p[0]) for p in pts], [float(p[1]) for p in pts]
        return min(xs), max(xs), min(ys), max(ys)

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.fillRect(self.rect(), QColor(CORES.fundo_vista))
        if self.secao is None:
            pintor.setPen(QColor(CORES.texto_secundario))
            pintor.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sem seção")
            return
        x0, x1, y0, y1 = self._caixa()
        w, h = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
        alto_legenda = 36 if self.legenda else 0
        esc = min((self.width() - 2 * MARGEM) / w, (self.height() - 2 * MARGEM - alto_legenda) / h)
        ox = (self.width() - esc * w) / 2 - esc * x0
        oy = (self.height() - alto_legenda + esc * h) / 2 + esc * y0

        def T(x, y):
            return QPointF(ox + esc * float(x), oy - esc * float(y))

        caminho = QPainterPath()
        for c in self.secao.contornos:
            caminho.addPolygon(QPolygonF([T(*p) for p in c] + [T(*c[0])]))
        for f in getattr(self.secao, "furos", ()) or ():
            caminho.addPolygon(QPolygonF([T(*p) for p in f] + [T(*f[0])]))
        caminho.setFillRule(Qt.FillRule.OddEvenFill)
        pintor.setPen(QPen(QColor(CORES.texto), 1.6))
        pintor.setBrush(QColor(CORES.no_corte))
        pintor.drawPath(caminho)
        # barras em escala (diâmetro real), cheias
        pintor.setPen(QPen(QColor(CORES.texto), 1))
        pintor.setBrush(QColor(CORES.texto))
        for b in self.secao.barras:
            r = max(2.5, b.bitola_mm / 2000 * esc)
            pintor.drawEllipse(T(b.x, b.y), r, r)
        # cotas da caixa (b em x embaixo, h em y à esquerda)
        cota = QPen(QColor(CORES.texto_secundario), 1)
        pintor.setPen(cota)
        yb = T(x0, y0).y() + 18
        a, d = QPointF(T(x0, y0).x(), yb), QPointF(T(x1, y0).x(), yb)
        pintor.drawLine(a, d)
        for p in (a, d):
            pintor.drawLine(QPointF(p.x(), p.y() - 5), QPointF(p.x(), p.y() + 5))
        pintor.drawText(QRectF(a.x(), yb + 2, d.x() - a.x(), 16), Qt.AlignmentFlag.AlignHCenter,
                        f"{w * 100:.0f} cm".replace(".", ","))
        xe = T(x0, y0).x() - 18
        a, d = QPointF(xe, T(x0, y0).y()), QPointF(xe, T(x0, y1).y())
        pintor.drawLine(a, d)
        for p in (a, d):
            pintor.drawLine(QPointF(p.x() - 5, p.y()), QPointF(p.x() + 5, p.y()))
        pintor.save()
        pintor.translate(xe - 4, (a.y() + d.y()) / 2)
        pintor.rotate(-90)
        pintor.drawText(QRectF(-40, -16, 80, 14), Qt.AlignmentFlag.AlignHCenter, f"{h * 100:.0f} cm".replace(".", ","))
        pintor.restore()
        # eixos do domínio a partir do centro da caixa
        c = T((x0 + x1) / 2, (y0 + y1) / 2)
        comp = min(self.width(), self.height()) * 0.18
        f = QFont(self.font())
        f.setBold(True)
        pintor.setFont(f)
        for (dx, dy, nome, cor) in ((1, 0, "x", CORES.vermelho), (0, -1, "y", CORES.petroleo)):
            pintor.setPen(QPen(QColor(cor), 1.4, Qt.PenStyle.DashLine))
            fim = QPointF(c.x() + dx * comp, c.y() + dy * comp)
            pintor.drawLine(c, fim)
            pintor.setPen(QColor(cor))
            pintor.drawText(QRectF(fim.x() - 8 + dx * 10, fim.y() - 8 + dy * 10, 16, 16),
                            Qt.AlignmentFlag.AlignCenter, nome)
        pintor.setFont(self.font())
        if self.legenda:
            pintor.setPen(QColor(CORES.texto))
            pintor.drawText(QRectF(6, self.height() - alto_legenda - 2, self.width() - 12, alto_legenda),
                            Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap, self.legenda)
