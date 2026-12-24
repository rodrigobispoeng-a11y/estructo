"""RS.3: figura da calculadora de reservatórios: a planta com as células, as aberturas da tampa e as medidas e, embaixo, o
corte com a água, o terreno e o lençol. Só geometria (`DadosReservatorio`), redesenhada a cada campo mudado."""
from __future__ import annotations

import itertools

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo_ui.janelas.croqui_calculadora import Croqui

AGUA = QColor(79, 155, 217, 70)
LINHA_AGUA = QColor("#2F7FBF")
TERRENO = QColor("#8A6A43")


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


class CroquiReservatorio(Croqui):
    margem = 40.0
    margem_direita = 70.0
    margem_baixo = 34.0

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiReservatorio")
        self.setMinimumHeight(420)
        self.d = None

    def definir(self, d, aviso: str = "") -> None:
        self.d, self.aviso = d, aviso
        self.update()

    # o mundo em cm: o corte com o fundo em y = 0 e a planta acima dele
    def _vao_entre(self) -> float:
        return 0.14 * max(self.d.largura + self.d.altura, 0.6 * self.d.comprimento) * 100 + 50

    def caixa(self) -> QRectF | None:
        d = self.d
        if d is None:
            return None
        lado = self._solo()
        total = d.altura * 100 + self._vao_entre() + d.largura * 100
        return QRectF(-lado, 0.0, d.comprimento * 100 + 2 * lado, total)

    def _solo(self) -> float:
        return 100 * max(0.4, 0.10 * self.d.comprimento, self.d.aba)

    def _faces(self, vaos) -> list[tuple[float, float]]:
        """(início, fim) de cada célula numa direção, cm."""
        t, x, saida = self.d.parede * 100, 0.0, []
        for b in vaos:
            x += t
            saida.append((x, x + b * 100))
            x += b * 100
        return saida

    def rodape(self) -> list[tuple[str, str]]:
        if self.d is None:
            return []
        v = self.d.volumes
        por = " + ".join(_n(x, 1) for x in v)
        return [(f"Volume útil: {por} = {_n(self.d.volume, 1)} m³" if len(v) > 1 else
                 f"Volume útil: {_n(self.d.volume, 1)} m³", "texto"),
                (f"Lâmina d'água {_n(self.d.lamina)} m; medidas em cm", "texto_secundario")]

    def desenhar(self, p: QPainter) -> None:
        self._corte(p)
        self._planta(p)

    def _ret(self, x0, y0, x1, y1) -> list[tuple[float, float]]:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    def _agua(self, p: QPainter, pontos) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(AGUA)
        p.drawPolygon(QPolygonF([self.tela(*q) for q in pontos]))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _planta(self, p: QPainter) -> None:
        d, y0 = self.d, self.d.altura * 100 + self._vao_entre()
        X, Y = d.comprimento * 100, d.largura * 100
        xs, ys = self._faces(d.vaos_x), self._faces(d.vaos_y)
        self.concreto(p, [(x, y0 + y) for x, y in self._ret(0, 0, X, Y)])
        k = 0
        for (b, c), (a, e) in itertools.product(ys, xs):
            k += 1
            cel = [(x, y0 + y) for x, y in self._ret(a, b, e, c)]
            p.setPen(QPen(self.cor("texto"), 1.4))
            p.setBrush(self.cor("fundo_campo"))
            p.drawPolygon(QPolygonF([self.tela(*q) for q in cel]))
            self._agua(p, cel)
            self.rotulo(p, self.tela((a + e) / 2, y0 + (b + c) / 2), f"Célula {k}" if len(d.volumes) > 1 else "Célula",
                        alinhamento=Qt.AlignmentFlag.AlignHCenter)
        if d.tampa > 0 and d.abertura > 0:
            p.setPen(QPen(self.cor("texto"), 1.0, Qt.PenStyle.DashLine))
            h, m = d.abertura * 50, d.abertura_dist * 100
            for (b, _c), (i, (a, e)) in itertools.product(ys, enumerate(xs)):
                cx = a + m if i < len(xs) / 2 else e - m
                p.drawPolygon(QPolygonF([self.tela(cx + u * h, y0 + b + m + v * h)
                                         for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]))
        for a, e in xs:
            self.cota(p, (a, y0 + Y), (e, y0 + Y), _n((e - a), 0), 14)
        for b, c in ys:
            self.cota(p, (X, y0 + b), (X, y0 + c), _n(c - b, 0), -14)
        self.cota(p, (0, y0), (X, y0), _n(X, 0), -14)
        self.cota(p, (0, y0), (0, y0 + Y), _n(Y, 0), 14)

    def _corte(self, p: QPainter) -> None:
        d = self.d
        X, H, f, s = d.comprimento * 100, d.altura * 100, d.fundo * 100, self._solo()
        t_ = d.tampa * 100
        topo = H - (d.defasagem_tampa * 100 if t_ else 0)
        terreno = {"Enterrado": H, "Semienterrado": d.enterrado * 100, "Apoiado": 0.0}.get(d.situacao)
        if terreno is not None:
            p.setPen(Qt.PenStyle.NoPen)
            cor = QColor(TERRENO)
            cor.setAlpha(46)
            p.setBrush(cor)
            for a, b in ((-s, 0.0), (X, X + s)):
                if terreno > 0:
                    p.drawPolygon(QPolygonF([self.tela(*q) for q in self._ret(a, 0, b, terreno)]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(TERRENO, 2))
            for a, b in ((-s, 0.0), (X, X + s)):
                p.drawLine(self.tela(a, terreno), self.tela(b, terreno))
            if d.profundidade_lencol is not None:
                na = max(0.0, terreno - d.profundidade_lencol * 100)
                p.setPen(QPen(LINHA_AGUA, 1.2, Qt.PenStyle.DashDotLine))
                for a, b in ((-s, 0.0), (X, X + s)):
                    p.drawLine(self.tela(a, na), self.tela(b, na))
                self.rotulo(p, self.tela(X + s, na) + QPointF(4, 0), "NA", "texto_secundario")
        xs = self._faces(d.vaos_x)
        aba = d.aba * 100
        self.concreto(p, self._ret(-aba, 0, X + aba, f))
        ini = [0.0] + [e for _a, e in xs]
        fim = [a for a, _e in xs] + [X]
        for k, (a, b) in enumerate(zip(ini, fim)):
            interna = 0 < k < len(ini) - 1
            self.concreto(p, self._ret(a, f, b, topo - t_ if interna and t_ else H))
        nivel = f + d.lamina * 100
        for a, e in xs:
            self._agua(p, self._ret(a, f, e, nivel))
            p.setPen(QPen(LINHA_AGUA, 1.2))
            p.drawLine(self.tela(a, nivel), self.tela(e, nivel))
        if t_:
            if d.defasagem_tampa > 0:
                self.concreto(p, self._ret(d.parede * 100, topo - t_, X - d.parede * 100, topo))
            else:
                self.concreto(p, self._ret(0, topo - t_, X, topo))
        m = d.misula * 100
        if m > 0:
            for a, e in xs:
                self.concreto(p, [(a, f), (a + m, f), (a, f + m)])
                self.concreto(p, [(e, f), (e - m, f), (e, f + m)])
        if d.situacao == "Suspenso":
            p.setPen(QPen(self.cor("texto"), 1.2))
            for a, b in zip(ini, fim):
                q = self.tela((a + b) / 2, 0)
                p.drawPolygon(QPolygonF([q, q + QPointF(-7, 11), q + QPointF(7, 11)]))
        self.cota(p, (X + s, 0), (X + s, H), _n(H, 0), -14)
        if d.situacao == "Semienterrado":
            self.cota(p, (-s, 0), (-s, terreno), _n(terreno, 0), 14)
        a, e = xs[0]
        self.rotulo(p, self.tela((a + e) / 2, (f + nivel) / 2), f"h = {_n(d.lamina * 100, 0)}",
                    alinhamento=Qt.AlignmentFlag.AlignHCenter)
