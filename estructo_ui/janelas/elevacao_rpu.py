"""Modo Elevação do editor de lajes protendidas (LP.3a, frente «Lajes protendidas», 06/12/2026).

O arranjo do modo Elevação do EAGLPRO do TQS (captura 06 do levantamento de 05/12/2026, só o arranjo): fundo preto,
quadro «Momentos fletores» em cima, «Perfil do cabo» embaixo com as excentricidades nos pontos notáveis, as linhas de
valores (Mcab e M) no pé e o painel de dados da RPU à direita. As cores dos diagramas são as do editor de armaduras de
lajes (positivo ciano, negativo vermelho, valores em verde; Eng. Rodrigo, 06/12/2026). Momento positivo desenhado para
baixo (lado tracionado). Sem cálculo aqui: tudo vem de `estructo.lajes.elevacao_rpu`.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo import unidades as un
from estructo.lajes import elevacao_rpu as el
from estructo.lajes import visualizar as lv
from estructo.modelo import protensao_lajes as pl

PRETO = QColor("#000000")
CIANO = QColor(lv.COR_POSITIVO)
VERMELHO = QColor(lv.COR_NEGATIVO)
VERDE = QColor(lv.COR_TEXTO)
AMARELO = QColor("#F2D95A")
AZUL = QColor("#2F8CFF")
CINZA = QColor("#8A8A8A")
BRANCO = QColor("#E8E8E8")
LARGURA_PAINEL = 300


def _texto_centrado(p: QPainter, x: float, y: float, texto: str) -> None:
    """Texto centrado em x com a linha de base em y."""
    p.drawText(QPointF(x - QFontMetricsF(p.font()).horizontalAdvance(texto) / 2.0, y), texto)


def _texto_a_direita(p: QPainter, q: QRectF, y: float, texto: str, margem: float = 10.0) -> None:
    """Texto encostado à direita de dentro do quadro (não invade o painel ao lado)."""
    p.drawText(QPointF(q.right() - margem - QFontMetricsF(p.font()).horizontalAdvance(texto), y), texto)


def _fmt(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",").replace("-0,00", "0,00")


class VistaElevacaoRpu(QWidget):
    """Elevação de uma RPU: `mostrar(rpu, elevacao, envoltoria, combinacao)`."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("elevacaoRpu")
        self.setMinimumSize(700, 420)
        self.rpu = None
        self.ev: el.ElevacaoRpu | None = None
        self.env = None
        self.combinacao = 0
        self.mensagem = "Escolha uma RPU (Elevação › Detalhar outra RPU) para ver a elevação."

    # --- dados
    def mostrar(self, rpu, ev: el.ElevacaoRpu | None, env, combinacao: int = 0) -> None:
        self.rpu, self.ev, self.env, self.combinacao = rpu, ev, env, combinacao
        self.update()

    def momentos(self) -> list[float]:
        """M por metro (kN·m/m) da combinação escolhida ao longo da RPU."""
        return self.env.por_metro(self.combinacao) if self.env is not None and self.env.combinacoes else []

    def rotulo_combinacao(self) -> str:
        return self.env.combinacoes[self.combinacao] if self.env is not None and self.env.combinacoes else "—"

    # --- conversões da tela
    @staticmethod
    def _um() -> str:
        return un.unidade_de_apresentacao("momento")

    @staticmethod
    def _uf() -> str:
        return un.unidade_de_apresentacao("forca")

    def _m(self, v: float) -> float:
        return un.de_interna(v, "momento", self._um())

    def _f(self, v: float) -> float:
        return un.de_interna(v, "forca", self._uf())

    def quadros(self) -> dict[str, QRectF]:
        """Retângulos (px) dos quadros: momentos, perfil, valores e painel."""
        w, h = float(self.width()), float(self.height())
        esq, dir_ = 118.0, w - LARGURA_PAINEL - 30.0
        topo = 16.0
        alt = h - 2 * topo
        return {"momentos": QRectF(esq, topo, dir_ - esq, 0.42 * alt),
                "perfil": QRectF(esq, topo + 0.46 * alt, dir_ - esq, 0.30 * alt),
                "valores": QRectF(esq, topo + 0.80 * alt, dir_ - esq, 0.20 * alt),
                "painel": QRectF(dir_ + 15.0, topo, LARGURA_PAINEL, alt)}

    def x_de(self, s: float, q: QRectF) -> float:
        L = max(self.ev.comprimento, 1e-9)
        return q.left() + 20.0 + (q.width() - 40.0) * (s - self.env.s[0]) / L

    # --- desenho
    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), PRETO)
        if self.ev is None or self.env is None or not self.env.s:
            p.setPen(BRANCO)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.mensagem)
            return
        q = self.quadros()
        self._momentos(p, q["momentos"])
        self._perfil(p, q["perfil"])
        self._valores(p, q["valores"])
        self._painel(p, q["painel"])

    def _titulo(self, p: QPainter, q: QRectF, texto: str) -> None:
        p.setPen(QPen(CINZA, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(q)
        p.setPen(CIANO)
        p.setFont(QFont("Consolas", 12))
        p.drawText(QPointF(q.left() + 12, q.top() + 22), texto)

    def _momentos(self, p: QPainter, q: QRectF) -> None:
        """M da combinação (ciano +, vermelho −, positivo para baixo) e as linhas de Mcab (amarelo tracejado):
        o M fica entre elas onde as fibras não tracionam."""
        self._titulo(p, q, f"Momentos fletores ({self._um()}/m)")
        ev, s, m = self.ev, self.env.s, self.momentos()
        mc = [ev.mcab(x) for x in s]
        escala_v = max([abs(v) for v in m] + [abs(v) for par in mc for v in par] + [1e-9])
        zero = q.top() + 36.0 + (q.height() - 46.0) * 0.5
        k = (q.height() - 56.0) * 0.5 / escala_v

        def y(v: float) -> float:
            return zero + k * v                      # positivo para baixo

        p.setPen(QPen(CINZA, 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(self.x_de(s[0], q), zero), QPointF(self.x_de(s[-1], q), zero))
        for idx, cor in ((0, AMARELO), (1, AMARELO)):
            p.setPen(QPen(cor, 1.2, Qt.PenStyle.DashLine))
            p.drawPolyline(QPolygonF([QPointF(self.x_de(x, q), y(par[idx])) for x, par in zip(s, mc)]))
        for (x0, v0), (x1, v1) in zip(zip(s, m), zip(s[1:], m[1:])):
            cor = CIANO if v0 + v1 >= 0 else VERMELHO
            p.setPen(QPen(cor, 2.0))
            p.drawLine(QPointF(self.x_de(x0, q), y(v0)), QPointF(self.x_de(x1, q), y(v1)))
        # valores nos picos de cada trecho entre pontos notáveis, em verde, centrados e afastados da linha e do Mcab
        # (regra de 22/11/2026: textos afastados das linhas): o positivo abaixo do pico, o negativo acima
        p.setFont(QFont("Consolas", 9))
        p.setPen(VERDE)
        for pn in ev.pontos:
            if pn.tipo == "ponta":
                continue
            i = min(range(len(s)), key=lambda j: abs(s[j] - pn.s))
            v = m[i]
            lim = mc[i][0] if v >= 0 else mc[i][1]
            ty = y(v) + 16.0 if v >= 0 else min(y(v), y(lim)) - 7.0
            _texto_centrado(p, self.x_de(s[i], q), ty, _fmt(self._m(v)))
        p.setPen(AMARELO)
        _texto_a_direita(p, q, q.top() + 22.0, "- - Mcab (fibras sem tração)")

    def _perfil(self, p: QPainter, q: QRectF) -> None:
        """Laje (h exagerado), centro de gravidade, cabo, excentricidades nos pontos notáveis, apoios e ancoragens."""
        self._titulo(p, q, "Perfil do cabo")
        ev = self.ev
        hcm = ev.h * 100.0
        base = q.bottom() - 26.0
        alt = q.height() - 62.0
        topo = base - alt

        def py(z: float) -> float:
            return base - alt * z / hcm

        x0, x1 = self.x_de(self.env.s[0], q), self.x_de(self.env.s[-1], q)
        p.setPen(QPen(BRANCO, 1))
        p.drawLine(QPointF(x0, topo), QPointF(x1, topo))
        p.drawLine(QPointF(x0, base), QPointF(x1, base))
        p.drawLine(QPointF(x0, topo), QPointF(x0, base))
        p.drawLine(QPointF(x1, topo), QPointF(x1, base))
        p.setPen(QPen(CINZA, 1, Qt.PenStyle.DashDotLine))
        p.drawLine(QPointF(x0, py(hcm / 2)), QPointF(x1, py(hcm / 2)))
        # cabo
        n = 240
        pts = []
        for i in range(n + 1):
            s = self.env.s[0] + ev.comprimento * i / n
            pts.append(QPointF(self.x_de(s, q), py(ev.cabo.z(s * 100.0))))
        p.setPen(QPen(AZUL, 2.4))
        p.drawPolyline(QPolygonF(pts))
        # pontos notáveis: linha amarela até o cabo e a excentricidade em cm (verde)
        p.setFont(QFont("Consolas", 9))
        for pn in ev.pontos:
            x = self.x_de(pn.s, q)
            z = ev.cabo.z(pn.s * 100.0)
            p.setPen(QPen(AMARELO, 1))
            p.drawLine(QPointF(x, py(hcm / 2)), QPointF(x, py(z)))
            e = z - hcm / 2
            p.setPen(VERDE)
            ty = py(z) + (15.0 if e < 0 else -7.0)
            texto = _fmt(e, 1)
            if pn.tipo == "ponta":                             # nas pontas, para dentro da laje (longe da linha)
                largura = QFontMetricsF(p.font()).horizontalAdvance(texto)
                p.drawText(QPointF(x + 5.0 if pn.s == ev.pontos[0].s else x - 5.0 - largura, py(z) - 7.0), texto)
            else:
                _texto_centrado(p, x, ty, texto)
            if pn.tipo == "apoio":
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(CIANO))
                p.drawRect(QRectF(x - 4.0, base + 2.0, 8.0, 10.0))
                p.setBrush(Qt.BrushStyle.NoBrush)
        # ancoragens: ativa = cunha (triângulo), passiva = círculo
        esquerda_ativa = self.rpu.ancoragem in ("Ativa à esquerda", "Duplamente ativa", "Alternada")
        direita_ativa = self.rpu.ancoragem in ("Ativa à direita", "Duplamente ativa", "Alternada")
        for x, ativa, lado in ((x0, esquerda_ativa, -1), (x1, direita_ativa, 1)):
            y = py(hcm / 2)
            p.setPen(QPen(BRANCO, 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if ativa:
                p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x + lado * 14.0, y - 6.0),
                                         QPointF(x + lado * 14.0, y + 6.0)]))
            else:
                p.drawEllipse(QPointF(x + lado * 8.0, y), 5.0, 5.0)
        if self.rpu.ancoragem == "Alternada":
            p.setPen(BRANCO)
            p.drawText(QPointF(x0, base + 22.0), "ancoragem alternada")
        p.setPen(CINZA)
        _texto_a_direita(p, q, q.top() + 22.0, "excentricidades em cm, comprimentos em m")

    def _valores(self, p: QPainter, q: QRectF) -> None:
        """Linhas de valores como o pé da elevação do TQS: s (m), Mcab,inf e M da combinação, em colunas."""
        p.setPen(QPen(CINZA, 1))
        p.drawRect(q)
        ev, s, m = self.ev, self.env.s, self.momentos()
        colunas = max(4, min(len(s), int(q.width() // 58)))
        idx = sorted({round(i * (len(s) - 1) / (colunas - 1)) for i in range(colunas)})
        p.setFont(QFont("Consolas", 8))
        um = f"({self._um()}/m)"
        linhas = (("s (m)", lambda i: _fmt(s[i]), BRANCO),
                  (f"Mcab {um}", lambda i: _fmt(self._m(ev.mcab(s[i])[0])), AMARELO),
                  (f"M {um}", lambda i: _fmt(self._m(m[i])), VERDE))
        passo = q.height() / (len(linhas) + 0.5)
        for k, (rot, f, cor) in enumerate(linhas):
            yb = q.top() + passo * (k + 1)
            p.setPen(cor)
            p.drawText(QPointF(q.left() - 110.0, yb), rot)
            for i in idx:
                p.drawText(QPointF(self.x_de(s[i], q) - 20.0, yb), f(i))

    def linhas_do_painel(self) -> list[str]:
        ev, r = self.ev, self.rpu
        uf = self._uf()
        esp = pl.espacamento(r, ev.n_adotado) * 100.0
        return [f"Combinação: {self.rotulo_combinacao()}", "",
                f"RPU        = {r.nome}",
                f"Cabos      = {ev.n_adotado}" + ("  (dado)" if ev.fixado else ""),
                f"Cord./cabo = {r.cordoalhas_por_cabo}",
                f"Diâmetro   = {_fmt(r.bitola, 1)} mm",
                f"Espaç.     = {_fmt(esp, 1)} cm",
                f"Perda      = {_fmt(100 * r.perda_estimada, 0)} %",
                f"P0         = {_fmt(self._f(ev.p0))} {uf}",
                f"Pinf       = {_fmt(self._f(ev.pinf))} {uf}",
                f"Aço        = {el._cordoalha_da_bitola(r.bitola)}",
                f"Hip. grelha= {'Sim' if r.hiperestatico_calculado else 'Não'}",
                f"Larg. RPU  = {_fmt(r.largura * 100, 0)} cm",
                f"Comp. RPU  = {_fmt(ev.comprimento * 100, 0)} cm",
                f"Altu. RPU  = {_fmt(ev.h * 100, 0)} cm",
                "",
                "Mcab = Pinf·ei + Pinf·Wi/S",
                "",
                "Número de cabos",
                f" pelos esforços (QP)   = {ev.n_esforcos}",
                f" mín. por 6h e 120 cm  = {ev.n_espacamento_max}",
                f" mín. por σcp ≥ 1 MPa  = {ev.n_compressao}",
                f" máx. por 5 cm         = {ev.n_espacamento_min}",
                f" ADOTADO               = {ev.n_adotado}"]

    def _painel(self, p: QPainter, q: QRectF) -> None:
        p.setPen(QPen(CIANO, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(q)
        p.setFont(QFont("Consolas", 10))
        y = q.top() + 24.0
        for linha in self.linhas_do_painel():
            p.drawText(QPointF(q.left() + 10.0, y), linha)
            y += 18.0
