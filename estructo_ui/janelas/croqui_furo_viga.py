"""P.12e2: figura viva da calculadora de furo em viga: a elevação do trecho (apoio, furo e furo vizinho) e o corte no
furo. Com o resultado em dia entram as peças do reforço nas posições do detalhe. Só desenha a entrada e o resultado
do núcleo (`vigas.calculadora_furo`)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo.aplicacoes.viga_desenho import _Viga
from estructo_ui.janelas.croqui_calculadora import COR_ACO, Croqui, _f

JUNTO = 2.75                       # cm, da borda do furo às barras do reforço (como no «Det. Fk»)


def _n(v: float) -> str:
    return _f(v, 0 if abs(v - round(v)) < 0.05 else 1)


class CroquiFuroViga(Croqui):
    APOIO = 20.0                   # cm de apoio desenhados
    VAO = 45.0                     # cm entre a elevação e o corte

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiFuroViga")
        self.setMinimumHeight(290)
        self.margem = 34.0
        self.margem_direita = 64.0
        self.margem_baixo = 52.0
        self.dados = None
        self.resultado = None

    def definir(self, dados, resultado=None) -> None:
        self.dados, self.resultado = dados, resultado
        self.update()

    def _medidas(self) -> dict:
        """Tudo em cm. As distâncias maiores que 1,5·h são encurtadas no desenho (a cota traz a real)."""
        d, r = self.dados, self.resultado
        h, a, hf = d.h * 100, d.largura * 100, d.altura_efetiva * 100
        ancoragem = max((p.ancoragem for p in r.reforco.pecas), default=0.0) if r is not None and r.reforco else 0.0
        minimo = max(1.5 * h, ancoragem + 12.0)
        da = min(d.dist_apoio * 100, minimo)
        df = None if d.dist_furo is None else min(d.dist_furo * 100, minimo)
        x0 = da
        fim = x0 + a + (minimo if df is None else df + a + 0.4 * h)
        return dict(h=h, bw=d.bw * 100, a=a, hf=hf, y1=h - d.topo * 100, y0=h - d.topo * 100 - hf, x0=x0, x1=x0 + a,
                    da=da, df=df, fim=fim)

    def caixa(self) -> QRectF | None:
        d = self.dados
        if d is None or min(d.bw, d.h, d.largura, d.altura_efetiva) <= 0 or d.topo < 0 or d.abaixo < 0:
            return None
        m = self._medidas()
        return QRectF(-self.APOIO, -14, self.APOIO + m["fim"] + self.VAO + m["bw"], m["h"] + 28)

    def _furo(self, p: QPainter, x0: float, y0: float, x1: float, y1: float, circular: bool) -> None:
        caixa = QRectF(self.tela(x0, y1), self.tela(x1, y0))
        p.setPen(QPen(self.cor("texto"), 1.4))
        p.setBrush(QBrush(self.cor("fundo_campo")))
        if circular:
            p.drawEllipse(caixa)
            dx, dy = caixa.width() * 0.146, caixa.height() * 0.146
            caixa = caixa.adjusted(dx, dy, -dx, -dy)
        else:
            p.drawRect(caixa)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(self.cor("texto_secundario"), 1))
        p.drawLine(caixa.topLeft(), caixa.bottomRight())
        p.drawLine(caixa.bottomLeft(), caixa.topRight())

    def _quebra(self, p: QPainter, x: float, h: float) -> None:
        p.setPen(QPen(self.cor("fundo_campo"), 3))
        p.drawLine(self.tela(x, -1), self.tela(x, h + 1))
        p.setPen(QPen(self.cor("texto"), 1.2))
        pts = [(x, -3), (x, h * 0.43), (x - 2, h * 0.47), (x + 2, h * 0.53), (x, h * 0.57), (x, h + 3)]
        p.drawPolyline(QPolygonF([self.tela(*q) for q in pts]))

    def desenhar(self, p: QPainter) -> None:
        d, m = self.dados, self._medidas()
        h, x0, x1, y0, y1 = m["h"], m["x0"], m["x1"], m["y0"], m["y1"]
        # elevação: o apoio em corte e a viga em vista
        self.concreto(p, [(-self.APOIO, -10), (0, -10), (0, h + 10), (-self.APOIO, h + 10)])
        p.setPen(QPen(self.cor("texto"), 1.6))
        p.setBrush(QBrush(self.cor("bloco_concreto")))
        p.drawPolygon(QPolygonF([self.tela(*q) for q in ((0, 0), (m["fim"], 0), (m["fim"], h), (0, h))]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        self._quebra(p, m["fim"], h)
        encurtado = m["da"] < d.dist_apoio * 100 - 0.5
        if encurtado:
            self._quebra(p, 0.12 * m["da"], h)
        self._reforco_elevacao(p, m)
        self._furo(p, x0, y0, x1, y1, d.circular)
        if m["df"] is not None:
            xv = x1 + m["df"]
            self._furo(p, xv, y0, xv + m["a"], y1, d.circular)
            self.cota(p, (x1, 0), (xv, 0), _n(d.dist_furo * 100), afastamento=-16)
        self.cota(p, (0, 0), (x0, 0), _n(d.dist_apoio * 100), afastamento=-16)
        self.cota(p, (x0, 0), (x1, 0), ("ø" if d.circular else "") + _n(m["a"]), afastamento=-16)
        self.rotulo(p, self.tela(-self.APOIO, h + 10) + QPointF(0, -10), "APOIO", "texto_secundario")
        self.rotulo(p, self.tela(0.12 * m["da"] if encurtado else 0, h) + QPointF(8, -10), "ELEVAÇÃO", "texto_secundario")
        # corte no furo: os dois banzos hachurados e o furo atravessando a largura
        xs = m["fim"] + self.VAO
        bw = m["bw"]
        for ya, yb in ((0, y0), (y1, h)):
            if yb > ya:
                self.concreto(p, [(xs, ya), (xs + bw, ya), (xs + bw, yb), (xs, yb)])
        self._furo(p, xs, y0, xs + bw, y1, False)
        self._reforco_corte(p, m, xs)
        for ya, yb in ((0, y0), (y0, y1), (y1, h)):
            if yb > ya:
                self.cota(p, (xs + bw, ya), (xs + bw, yb), _n(yb - ya), afastamento=-20)
        self.cota(p, (xs, 0), (xs + bw, 0), _n(bw), afastamento=-16)
        self.rotulo(p, self.tela(xs, h) + QPointF(0, -10), "CORTE", "texto_secundario")

    def _pecas(self):
        r = self.resultado
        return r.reforco if r is not None else None

    def _reforco_elevacao(self, p: QPainter, m: dict) -> None:
        fa = self._pecas()
        if fa is None:
            return
        c = self.dados.cobrimento * 100
        x0, x1, h = m["x0"], m["x1"], m["h"]
        ys, yi = m["y1"] + JUNTO, m["y0"] - JUNTO
        fino, grosso = QPen(QColor(COR_ACO), 1.1), QPen(QColor(COR_ACO), 2.2)
        for papel, y, ya, yb in (("sup", ys, ys, h - c), ("inf", yi, c, yi)):
            e, b = fa.peca(papel, "estribo"), fa.peca(papel, "barra")
            p.setPen(fino)
            for i in range(e.qtd if e is not None else 0):
                x = x0 + (i + 0.5) * (x1 - x0) / e.qtd
                p.drawLine(self.tela(x, ya), self.tela(x, yb))
            p.setPen(grosso)
            if b is not None:
                p.drawLine(self.tela(x0 - b.ancoragem, y), self.tela(x1 + b.ancoragem, y))
        s = fa.peca("suspensao", "estribo")
        p.setPen(fino)
        for dx in _Viga._xs_suspensao(s.qtd // 2 // s.por_posicao, fa.faixa):
            for x in (x0 - dx, x1 + dx):
                p.drawLine(self.tela(x, c), self.tela(x, h - c))

    def _reforco_corte(self, p: QPainter, m: dict, xs: float) -> None:
        fa = self._pecas()
        if fa is None:
            return
        c, bw, h = self.dados.cobrimento * 100, m["bw"], m["h"]
        p.setPen(QPen(QColor(COR_ACO), 1.1))
        p.drawRoundedRect(QRectF(self.tela(xs + c, h - c), self.tela(xs + bw - c, c)), 3, 3)
        for papel, y in (("sup", m["y1"] + JUNTO), ("inf", m["y0"] - JUNTO)):
            b = fa.peca(papel, "barra")
            folga = c + 1.2
            for i in range(b.qtd if b is not None else 0):
                self.barra(p, xs + folga + i * (bw - 2 * folga) / max(1, b.qtd - 1), y, b.phi)

    def rodape(self) -> list[tuple[str, str]]:
        d = self.dados
        if self.caixa() is None:
            return []
        linhas = [(f"{d.nome} · viga {_n(d.bw * 100)}/{_n(d.h * 100)} · cotas em cm; distâncias longas encurtadas no "
                   "desenho", "texto")]
        if self._pecas() is not None:
            linhas.append(("━ reforço do furo: barras, estribos dos banzos e suspensão", "vermelho"))
        return linhas
