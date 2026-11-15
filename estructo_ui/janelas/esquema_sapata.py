"""P.12d3: esquema do corte A-A da sapata, sem escala, para orientar a leitura dos campos da aba Geometria.

Só desenha os valores informados (B, h, h0, folga, concreto magro e o lado do pilar em x); nada é calculado aqui e o
desenho em escala continua sendo o do documento à direita.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo_ui.tema import CORES


def _cm(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",")


class EsquemaSapata(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("esquemaSapata")
        self.setMinimumHeight(190)
        self.valores: dict = {}

    def mostrar(self, B: float, h: float, magro: float, pilar_x: float | None = None,
                h0: float | None = None, folga: float | None = None) -> None:
        """Valores em cm; `h0` só na trapezoidal (com `folga` da plataforma)."""
        self.valores = {"B": B, "h": h, "magro": magro, "pilar_x": pilar_x, "h0": h0, "folga": folga}
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802 (nome do Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.valores:
            return
        v = self.valores
        largura, altura = self.width(), self.height()
        # proporções fixas (sem escala): base larga e baixa, pilar no centro
        x0, x1 = largura * 0.30, largura * 0.78
        y_base = altura - 62                  # face inferior da sapata
        alto = min(70.0, altura * 0.36)
        y_topo = y_base - alto
        cx = (x0 + x1) / 2
        lp = (x1 - x0) * 0.22
        if v["pilar_x"] and v["B"]:
            lp = max(18.0, min((x1 - x0) * 0.6, (x1 - x0) * v["pilar_x"] / v["B"]))
        trap = v["h0"] is not None
        contorno = QPen(QColor(CORES.texto), 1.6)
        p.setPen(contorno)
        p.setBrush(QColor(CORES.no_corte))
        if trap:
            fol = (x1 - x0) * 0.06
            y_borda = y_base - alto * 0.45
            pts = [QPointF(x0, y_base), QPointF(x1, y_base), QPointF(x1, y_borda),
                   QPointF(cx + lp / 2 + fol, y_topo), QPointF(cx - lp / 2 - fol, y_topo), QPointF(x0, y_borda)]
        else:
            pts = [QPointF(x0, y_base), QPointF(x1, y_base), QPointF(x1, y_topo), QPointF(x0, y_topo)]
        p.drawPolygon(QPolygonF(pts))
        # pilar (arranque) com a linha de interrupção
        topo_pilar = y_topo - 46
        p.drawRect(QRectF(cx - lp / 2, topo_pilar, lp, y_topo - topo_pilar))
        p.setPen(QPen(QColor(CORES.texto), 1.2))
        p.drawPolyline(QPolygonF([QPointF(cx - lp / 2 - 4, topo_pilar), QPointF(cx - 3, topo_pilar),
                                  QPointF(cx, topo_pilar - 5), QPointF(cx + 3, topo_pilar + 4),
                                  QPointF(cx + lp / 2 + 4, topo_pilar)]))
        # concreto magro (faixa pontilhada)
        alto_magro = 7 if v["magro"] else 0
        if alto_magro:
            p.setPen(QPen(QColor(CORES.texto_secundario), 1))
            p.setBrush(QBrush(QColor(CORES.texto_secundario), Qt.BrushStyle.Dense6Pattern))
            p.drawRect(QRectF(x0, y_base, x1 - x0, alto_magro))
        # cotas
        cota = QColor(CORES.petroleo)
        p.setPen(QPen(cota, 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        xc = x0 - 16
        self._cota_v(p, xc, y_topo if not trap else y_topo, y_base)
        texto = QColor(CORES.texto)
        p.setPen(texto)
        p.drawText(QRectF(4, (y_topo + y_base) / 2 - 10, xc - 10, 20),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"h = {_cm(v['h'])} cm")
        if trap:
            p.setPen(QPen(cota, 1.2))
            self._cota_v(p, x1 + 14, y_base - alto * 0.45, y_base)
            p.setPen(texto)
            p.drawText(QRectF(x1 + 20, y_base - alto * 0.45, largura - x1 - 22, alto * 0.45),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"h0 = {_cm(v['h0'])} cm")
        if alto_magro:
            p.drawText(QRectF(4, y_base - 2, xc - 10, 32), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
                       f"{_cm(v['magro'])} cm\n(concreto magro)")
        yb = y_base + alto_magro + 16
        p.setPen(QPen(cota, 1.2))
        p.drawLine(QPointF(x0, yb), QPointF(x1, yb))
        for x in (x0, x1):
            p.drawLine(QPointF(x, yb - 5), QPointF(x, yb + 5))
        p.setPen(texto)
        p.drawText(QRectF(x0, yb + 2, x1 - x0, 18), Qt.AlignmentFlag.AlignHCenter,
                   f"B = {_cm(v['B'])} cm (planta)")
        p.end()

    @staticmethod
    def _cota_v(p: QPainter, x: float, ya: float, yb: float) -> None:
        p.drawLine(QPointF(x, ya), QPointF(x, yb))
        for y in (ya, yb):
            p.drawLine(QPointF(x - 5, y), QPointF(x + 5, y))
