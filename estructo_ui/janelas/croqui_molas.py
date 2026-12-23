"""P.12e4: figura viva da calculadora de molas de fundação: à esquerda, o perfil da sondagem com a sapata ou o bloco sobre
estacas na profundidade de apoio; à direita, a planta cotada com os eixos x e y das molas. Só desenha a entrada."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPen, QPolygonF

from estructo.fundacoes import molas as mo
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo_ui.janelas.croqui_calculadora import _CORES_SOLO, Croqui


def _n(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


class CroquiMolas(Croqui):
    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiMolas")
        self.setMinimumHeight(300)
        self.margem = 26.0
        self.margem_baixo = 14.0
        self.dados = None

    def definir(self, dados) -> None:
        self.dados = dados
        self.update()

    def caixa(self) -> QRectF | None:
        d = self.dados
        if d is None or not d.camadas or not d.spt or (d.tipo == mo.SAPATA and min(d.b, d.l) <= 0):
            return None
        self.margem_direita = 0.46 * self.width()               # px da planta
        self._fundo = max([c.base for c in d.camadas] + [z for z, _n_ in d.spt] + [d.cota_apoio + 1.0])
        util_x, util_y = self.width() * 0.54 - self.margem, self.height() - self.margem - self.margem_baixo
        self._largura = max(self._fundo * max(util_x, 50.0) / max(util_y, 50.0), 3.0)
        return QRectF(0, -self._fundo, self._largura, self._fundo)

    def _dim_planta(self) -> tuple[float, float]:
        """Lados do contorno em planta (m): a sapata, ou o bloco com meio diâmetro mais 15 cm além dos eixos."""
        d = self.dados
        if d.tipo == mo.SAPATA:
            return d.b, d.l
        pos = mo.posicoes(d.n_estacas, d.espacamento)
        folga = d.diametro + 0.30
        return (max(x for x, _ in pos) - min(x for x, _ in pos) + folga,
                max(y for _, y in pos) - min(y for _, y in pos) + folga)

    def desenhar(self, p) -> None:
        self._perfil(p)
        self._planta(p)

    def _perfil(self, p) -> None:
        d, w = self.dados, self._largura
        for c in d.camadas:
            ret = QRectF(self.tela(0, -c.topo), self.tela(w, -min(c.base, self._fundo)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(*_CORES_SOLO.get(c.solo.split()[0], (160, 160, 160)), 70))
            p.drawRect(ret)
            p.setPen(QPen(self.cor("texto_secundario"), 1, Qt.PenStyle.DashLine))
            p.drawLine(ret.bottomLeft(), ret.bottomRight())
            if ret.height() > 16:
                self.rotulo(p, QPointF(ret.right() - 4, ret.bottom() - 10), c.solo, "texto", Qt.AlignmentFlag.AlignRight)
        p.setPen(QPen(self.cor("texto"), 2))
        p.drawLine(self.tela(0, 0), self.tela(w, 0))
        nmax = max([n for _z, n in d.spt] + [1.0])
        cor, antes = QColor(self.cor("petroleo")), 0.0
        cor.setAlpha(170)
        for z, n in sorted(d.spt):
            r = QRectF(self.tela(w * 0.02, -antes), self.tela(w * (0.02 + 0.22 * n / nmax), -z)).adjusted(0, 1, 0, -1)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(cor)
            p.drawRect(r)
            if r.height() > 10:
                self.rotulo(p, QPointF(r.right() + 3, r.center().y()), _n(n), "texto")
            antes = z
        self.rotulo(p, self.tela(w * 0.02, 0) + QPointF(0, -10), "NSPT", "texto_secundario")
        # fundação: largura em escala, com um mínimo para aparecer
        xc, df = 0.52 * w, d.cota_apoio
        lado, _l = self._dim_planta()
        meia = max(lado / 2.0, 12.0 / self.esc)
        alt = min(max(0.35, 9.0 / self.esc), max(df, 9.0 / self.esc))
        if d.tipo == mo.BLOCO:
            p.setPen(QPen(self.cor("texto"), 1.2))
            p.setBrush(QBrush(self.cor("bloco_estaca")))
            me = max(d.diametro / 2.0, 2.5 / self.esc)
            for x in sorted({round(x, 4) for x, _y in mo.posicoes(d.n_estacas, d.espacamento)}):
                p.drawRect(QRectF(self.tela(xc + x - me, -df), self.tela(xc + x + me, -max(d.ponta, df))))
        pilar = max(0.12, 4.0 / self.esc)
        self.concreto(p, [(xc - pilar, -df + alt), (xc + pilar, -df + alt), (xc + pilar, 0.0), (xc - pilar, 0.0)], False)
        self.concreto(p, [(xc - meia, -df), (xc + meia, -df), (xc + meia, -df + alt), (xc - meia, -df + alt)])
        self.cota(p, (xc + meia, -df), (xc + meia, 0.0), _n(df), afastamento=-16)
        if d.tipo == mo.BLOCO and d.ponta > df:
            self.cota(p, (xc + meia, -d.ponta), (xc + meia, -df), _n(d.ponta - df), afastamento=-16)

    def _planta(self, p) -> None:
        d = self.dados
        bx, by = self._dim_planta()
        # no bloco de 3 o centro das estacas (origem das molas) não é o meio do contorno
        ys = [y for _x, y in mo.posicoes(d.n_estacas, d.espacamento)] if d.tipo == mo.BLOCO else [0.0]
        yc = (max(ys) + min(ys)) / 2.0
        y0, y1 = yc - by / 2, yc + by / 2
        x0 = self.width() * 0.56
        larg, alt = self.width() - x0 - 70.0, self.height() - 118.0
        esc = min(larg / bx, alt / by)
        guarda = self._origem, self.esc
        # o mesmo desenho de cotas, com a origem no centro da planta e a escala dela
        self._origem, self.esc = (x0 + 40.0 + larg / 2.0, 56.0 + alt / 2.0 + yc * esc), esc
        cantos = [(-bx / 2, y0), (bx / 2, y0), (bx / 2, y1), (-bx / 2, y1)]
        self.concreto(p, cantos, False)
        if d.tipo == mo.BLOCO:
            pos = mo.posicoes(d.n_estacas, d.espacamento)
            p.setPen(QPen(self.cor("texto"), 1.3))
            p.setBrush(QBrush(self.cor("bloco_estaca")))
            m = d.diametro / 2.0
            for x, y in pos:
                r = QRectF(self.tela(x - m, y + m), self.tela(x + m, y - m))
                p.drawRect(r) if d.tipo_estaca in pm.QUADRADAS else p.drawEllipse(r)
            p.setBrush(Qt.BrushStyle.NoBrush)
            if len(pos) > 1:
                self.cota(p, (pos[0][0], y0), (pos[1][0], y0), _n(d.espacamento), afastamento=-16)
            if max(ys) > min(ys):
                self.cota(p, (-bx / 2, max(ys)), (-bx / 2, min(ys)), _n(max(ys) - min(ys)), afastamento=-16)
        else:
            self.cota(p, (-bx / 2, -by / 2), (bx / 2, -by / 2), _n(bx), afastamento=-16)
            self.cota(p, (-bx / 2, by / 2), (-bx / 2, -by / 2), _n(by), afastamento=-16)
        c = self.tela(0, 0)
        p.setPen(QPen(self.cor("petroleo"), 1.8))
        for fim, a, b, nome, lugar in ((self.tela(bx / 2, 0) + QPointF(22, 0), (-8, -4), (-8, 4), "x", (4, 0)),
                                       (self.tela(0, y1) + QPointF(0, -22), (-4, 8), (4, 8), "y", (6, 0))):
            p.setPen(QPen(self.cor("petroleo"), 1.8))
            p.setBrush(QBrush(self.cor("petroleo")))
            p.drawLine(c, fim)
            p.drawPolygon(QPolygonF([fim, fim + QPointF(*a), fim + QPointF(*b)]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            self.rotulo(p, fim + QPointF(*lugar), nome, "petroleo")
        self._origem, self.esc = guarda
        self.rotulo(p, QPointF(x0, 14), "PLANTA (m)", "texto_secundario")
