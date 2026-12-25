"""Desenho do objeto paramétrico na janela da biblioteca (N.7): os sólidos com os valores da tela, vistos em isométrica,
ou de frente quando o objeto é uma treliça. Só desenho, pela mesma malha do 3D (`geometria.volumetria.malha`)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo.geometria import volumetria as gv
from estructo.geometria.booleanas import _forma

MARGEM = 14
COR_DO_BANZO, COR_DO_PAR = QColor("#5b6b7a"), QColor("#c0762b")
ALTURA_DOS_CORTES = 0.45           # N.8: parte do desenho que fica com os cortes do banzo
LADOS_DO_CIRCULO = 24
_C30, _S30 = math.cos(math.radians(30)), math.sin(math.radians(30))


def projetar(p, de_frente: bool) -> tuple[float, float, float]:
    """(horizontal, vertical, profundidade); a profundidade cresce para longe de quem olha (de −y)."""
    x, y, z = p
    if de_frente:
        return x, z, y
    return (x - y) * _C30, z + (x + y) * _S30, x + y - z


class PreviaParametrico(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("previaParametrico")
        self.setMinimumHeight(150)
        self.faces: list[tuple[float, QColor, list[tuple[float, float]]]] = []
        self.arestas: list[tuple[tuple[float, float], tuple[float, float]]] = []
        self.cortes: list = []

    def mostrar(self, objetos, de_frente: bool = False, cortes=()) -> None:
        """`cortes` (N.8): (título, contornos do banzo, contornos do par), cada contorno em pontos (x, y) em m, desenhados embaixo."""
        self.faces, self.arestas, self.cortes = [], [], list(cortes)
        frente: dict[tuple, object] = {}
        for o in objetos or ():                     # de frente, as treliças iguais ficam uma atrás da outra: basta uma
            chave = (_forma(o), round(o.origem[0], 6), round(o.cota_base, 6), o.angulo, o.cor_efetiva()) if de_frente else o.id
            frente.setdefault(chave, o)
        for o in frente.values():
            vert, tris = gv.malha(o, 0.0, LADOS_DO_CIRCULO)
            proj = [projetar(v, de_frente) for v in vert]
            base = QColor(o.cor_efetiva())
            for a, b, c in tris:
                pa, pb, pc = proj[a], proj[b], proj[c]
                area = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0])
                if area <= 1e-12:                   # de costas ou de perfil para quem olha
                    continue
                self.faces.append(((pa[2] + pb[2] + pc[2]) / 3, base.darker(100 + self._sombra(vert, a, b, c)),
                                   [p[:2] for p in (pa, pb, pc)]))
            if de_frente:
                self.arestas += [(proj[a][:2], proj[b][:2]) for a, b in gv.arestas_vivas(vert, tris)]
        self.faces.sort(key=lambda f: -f[0])
        self.update()

    @staticmethod
    def _sombra(vert, a: int, b: int, c: int) -> int:
        """0 na face de cima, mais escuro nas laterais (a de x mais que a de y)."""
        u = [vert[b][k] - vert[a][k] for k in range(3)]
        v = [vert[c][k] - vert[a][k] for k in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        t = math.sqrt(sum(q * q for q in n)) or 1.0
        return int(round(45 * abs(n[0]) / t + 20 * abs(n[1]) / t))

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.faces:
            return
        xs = [q[0] for _, _, f in self.faces for q in f]
        ys = [q[1] for _, _, f in self.faces for q in f]
        area = QRectF(self.rect()).adjusted(MARGEM, MARGEM, -MARGEM, -MARGEM)
        if self.cortes:
            baixo = QRectF(area.left(), area.bottom() - ALTURA_DOS_CORTES * area.height(), area.width(),
                           ALTURA_DOS_CORTES * area.height())
            area.setBottom(baixo.top() - MARGEM / 2)
            self._desenhar_cortes(p, baixo)
        escala = min(area.width() / max(max(xs) - min(xs), 1e-9), area.height() / max(max(ys) - min(ys), 1e-9))
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        ponto = lambda q: QPointF(area.center().x() + (q[0] - cx) * escala,      # noqa: E731
                                  area.center().y() - (q[1] - cy) * escala)
        for _, cor, f in self.faces:
            p.setPen(QPen(cor, 0.6))                # a mesma cor na linha fecha a emenda entre os triângulos
            p.setBrush(cor)
            p.drawPolygon(QPolygonF([ponto(q) for q in f]))
        p.setPen(QPen(self.palette().windowText().color(), 0.7))
        for a, b in self.arestas:
            p.drawLine(ponto(a), ponto(b))

    def _desenhar_cortes(self, p: QPainter, area: QRectF) -> None:
        """Os cortes lado a lado, na mesma escala, com o título embaixo de cada um."""
        texto = p.fontMetrics().height() + 4
        coluna = area.width() / len(self.cortes)
        todas = [c for _, banzo, par in self.cortes for c in (*banzo, *par)]
        x0, x1 = min(q[0] for c in todas for q in c), max(q[0] for c in todas for q in c)
        y0, y1 = min(q[1] for c in todas for q in c), max(q[1] for c in todas for q in c)
        escala = min((coluna - 2 * MARGEM) / (x1 - x0), (area.height() - texto) / (y1 - y0))
        for k, (titulo, banzo, par) in enumerate(self.cortes):
            centro = area.left() + (k + 0.5) * coluna
            for contornos, cor in ((banzo, COR_DO_BANZO), (par, COR_DO_PAR)):
                p.setPen(QPen(cor, 0.6))
                p.setBrush(cor)
                for contorno in contornos:
                    p.drawPolygon(QPolygonF([QPointF(centro + (x - (x0 + x1) / 2) * escala, area.bottom() - texto - (y - y0) * escala)
                                             for x, y in contorno]))
            p.setPen(self.palette().windowText().color())
            p.drawText(QRectF(centro - coluna / 2, area.bottom() - texto, coluna, texto), Qt.AlignCenter, titulo)
