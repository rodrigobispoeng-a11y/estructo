"""W.10b (05/12/2026): janela da calculadora de viga protendida com o funcionamento e o arranjo do V-PRO do TQS.

Pedidos do Eng. Rodrigo (05/12/2026, 18h13–18h34 Cuiabá): layout e forma de inserção dos dados iguais aos do V-PRO;
a viga vem do modelador (marcada como protendida, com a geometria, as cargas e os esforços do processamento global) ou
é avulsa (biapoiada: vão, pilares, bw, h, M e V); cabos por pontos e por grips a cada 1/12 do vão, que só aparecem com
o cabo selecionado, arrasto suave que respeita o raio mínimo da cordoalha e o cobrimento; botão que gera o detalhamento
da armadura passiva no padrão do Estructo com o As da calculadora.

Arranjo (capturas 01–22 do V-PRO em /mnt/project-files/estructo/vpro, só o arranjo e o fluxo): menu Arquivo, Editar
(Protensão › Cabos, Etapas, Seções), Resultados (Tensão, Flexão, Cisalhamento, Protensão); barra de botões; árvore da
viga à esquerda (Esforços, Protensão – Força, Protensão – Traçado, ELS-D, ELS-F, ELS-W, ELU-ATO, Armadura passiva;
vermelho = não atende); área gráfica preta; escalas de diagrama e de texto embaixo. Sem cálculo aqui: tudo vem de
`estructo.protensao.vpro`. Unidades da tela como o V-PRO: cm, tf (1 tf = 10 kN), tf·m e MPa.
"""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QListWidget, QMainWindow,
                               QMessageBox, QPushButton, QSlider, QSpinBox, QSplitter, QTableWidget,
                               QTableWidgetItem, QTabWidget, QToolBar, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from estructo.protensao import vpro

TF = 10.0                                    # kN por tf (o V-PRO e o VigaCalc)
PRETO, BRANCO = QColor(0, 0, 0), QColor(235, 235, 235)
VERDE, VERMELHO, AMARELO = QColor(0, 220, 0), QColor(230, 40, 40), QColor(235, 220, 0)
AZUL, CINZA, CIANO = QColor(60, 90, 255), QColor(70, 70, 70), QColor(0, 220, 220)
ITENS = ("Esforços", "Protensão - Força", "Protensão - Traçado", "ELS-D", "ELS-F", "ELS-W", "ELU-ATO",
         "Armadura passiva")


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


# ---------------------------------------------------------------------------------------------- entrada avulsa
class DialogoVigaAvulsa(QDialog):
    """Viga avulsa biapoiada (pedido do Eng. Rodrigo, 05/12/2026 18h31): vão, pilares, seção, fck e esforços
    máximos por natureza."""

    CAMPOS = (("vao", "Vão entre eixos (cm)", 1000.0, 50.0, 5000.0, 1),
              ("pilar_esq", "Pilar esquerdo (cm)", 30.0, 10.0, 300.0, 1),
              ("pilar_dir", "Pilar direito (cm)", 30.0, 10.0, 300.0, 1),
              ("bw", "Largura bw (cm)", 30.0, 10.0, 300.0, 1),
              ("h", "Altura h (cm)", 50.0, 15.0, 300.0, 1),
              ("fck", "fck (MPa)", 25.0, 20.0, 90.0, 0),
              ("mg", "Mg máx. permanente (tf·m)", 10.0, 0.0, 10000.0, 2),
              ("mq", "Mq máx. variável (tf·m)", 4.0, 0.0, 10000.0, 2),
              ("vg", "Vg máx. permanente (tf)", 4.0, 0.0, 10000.0, 2),
              ("vq", "Vq máx. variável (tf)", 1.6, 0.0, 10000.0, 2))

    def __init__(self, pai=None):
        super().__init__(pai)
        self.setWindowTitle("Viga protendida avulsa (biapoiada)")
        f = QFormLayout(self)
        self.campos = {}
        for nome, rotulo, padrao, lo, hi, casas in self.CAMPOS:
            c = QDoubleSpinBox()
            c.setObjectName(nome)
            c.setRange(lo, hi)
            c.setDecimals(casas)
            c.setValue(padrao)
            self.campos[nome] = c
            f.addRow(rotulo, c)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def viga(self) -> vpro.VigaVPro:
        v = {k: c.value() for k, c in self.campos.items()}
        return vpro.viga_avulsa("V1", v["vao"], v["pilar_esq"], v["pilar_dir"], v["bw"], v["h"], v["fck"],
                                v["mg"] * TF, v["mq"] * TF, v["vg"] * TF, v["vq"] * TF)


# ---------------------------------------------------------------------------------------------- área gráfica
class _Tela:
    """Escala de uma elevação (x em cm da viga, y em cm da altura) num retângulo da tela."""

    def __init__(self, ret: QRectF, comprimento: float, h: float, exagero: float = 1.0):
        self.ret = ret
        self.k = ret.width() / comprimento
        self.kv = self.k * exagero
        self.h = h

    def p(self, x: float, z: float) -> QPointF:
        return QPointF(self.ret.left() + x * self.k, self.ret.top() + (self.h - z) * self.kv)

    def x_de(self, px: float) -> float:
        return (px - self.ret.left()) / self.k

    def z_de(self, py: float) -> float:
        return self.h - (py - self.ret.top()) / self.kv


def _desenhar_viga(p: QPainter, v: vpro.VigaVPro, t: _Tela, cabos=None, cabo_sel: int | None = None,
                   texto: float = 1.0, preenchida: bool = False, x_secao: float | None = None):
    """Elevação da viga com os pilares, as cotas e os cabos (como as capturas 01 e 03)."""
    h = v.secao.h
    pen = QPen(BRANCO, 1)
    p.setPen(pen)
    if preenchida:
        p.setBrush(QBrush(CINZA))
        p.drawRect(QRectF(t.p(0, h), t.p(v.comprimento, 0)))
        for a, b in v.apoios:
            p.drawRect(QRectF(t.p(a, 0), t.p(b, -0.6 * h)))
        p.setBrush(Qt.BrushStyle.NoBrush)
    else:
        p.drawLine(t.p(0, h), t.p(v.comprimento, h))
        bordas = [0.0]
        for a, b in v.apoios:
            bordas += [a, b]
        bordas.append(v.comprimento)
        for (a, b) in zip(bordas[1::2], bordas[2::2]):
            if b > a:
                p.drawLine(t.p(a, 0), t.p(b, 0))
        p.drawLine(t.p(0, h), t.p(0, 0))
        p.drawLine(t.p(v.comprimento, h), t.p(v.comprimento, 0))
        for a, b in v.apoios:
            p.drawLine(t.p(a, 0), t.p(a, -0.3 * h))
            p.drawLine(t.p(b, 0), t.p(b, -0.3 * h))
    fonte = QFont("Consolas", max(6, int(8 * texto)))
    p.setFont(fonte)
    for i, (a, b) in enumerate(v.apoios, start=1):
        p.setPen(QColor(240, 140, 60) if preenchida else BRANCO)
        ultimo = i == len(v.apoios)
        p.drawText(t.p(a, -0.25 * h) + QPointF(-8 * len(f"P{i}") * texto - 6, 0) if ultimo else
                   t.p(b, -0.25 * h) + QPointF(6, 0), f"P{i}")
    # cotas: larguras dos pilares e vãos livres (verde)
    y_cota = -0.9 * h if preenchida else -0.6 * h
    p.setPen(QPen(BRANCO, 1))
    marcas = sorted({0.0, v.comprimento} | {a for a, _b in v.apoios} | {b for _a, b in v.apoios})
    p.drawLine(t.p(0, y_cota), t.p(v.comprimento, y_cota))
    for x in marcas:
        p.drawLine(t.p(x, y_cota) + QPointF(0, -5), t.p(x, y_cota) + QPointF(0, 5))
    p.setPen(VERDE)
    for a, b in zip(marcas, marcas[1:]):
        p.drawText(QRectF(t.p(a, y_cota) + QPointF(0, 2), t.p(b, y_cota) + QPointF(0, 18)),
                   Qt.AlignmentFlag.AlignCenter, _n(b - a, 0))
    for k, c in enumerate(cabos or ()):
        xs = np.linspace(c.x0, c.x1, 300)
        poli = QPolygonF([t.p(x, c.z(x)) for x in xs])
        p.setPen(QPen(CIANO if k == cabo_sel else AZUL, 2 if k == cabo_sel else 1.5))
        p.drawPolyline(poli)
    if x_secao is not None:
        p.setPen(QPen(AMARELO, 1.5))
        p.drawLine(t.p(x_secao, h + 0.05 * h), t.p(x_secao, -0.05 * h))


def _desenhar_grafico(p: QPainter, ret: QRectF, xs, series, titulo: str, rotulo_y: str, texto: float,
                      limites=(), x_secao=None, comprimento=None, cores=None, inverter: bool = False):
    """Diagrama ao longo da viga numa caixa com grade (capturas 18–22): séries [(rótulo, y)], linhas de limite
    vermelhas [(valor, texto)], linha amarela na seção escolhida."""
    p.setPen(QPen(BRANCO, 1))
    p.drawRect(ret)
    todos = np.concatenate([np.asarray(y, float) for _r, y in series] + [np.array([v for v, _t in limites] + [0.0])])
    lo, hi = float(np.min(todos)), float(np.max(todos))
    if hi - lo < 1e-9:
        lo, hi = lo - 1.0, hi + 1.0
    folga = 0.1 * (hi - lo)
    lo, hi = lo - folga, hi + folga
    L = comprimento or float(xs[-1])

    def pt(x, y):
        yy = (y - lo) / (hi - lo)
        if inverter:
            yy = 1.0 - yy
        return QPointF(ret.left() + x / L * ret.width(), ret.bottom() - yy * ret.height())

    p.setPen(QPen(QColor(90, 90, 90), 1, Qt.PenStyle.DotLine))
    for i in range(1, 10):
        x = ret.left() + ret.width() * i / 10
        p.drawLine(QPointF(x, ret.top()), QPointF(x, ret.bottom()))
    p.setPen(QPen(QColor(150, 150, 150), 1))
    p.drawLine(pt(0, 0), pt(L, 0))
    fonte = QFont("Consolas", max(6, int(7 * texto)))
    p.setFont(fonte)
    p.setPen(BRANCO)
    p.drawText(QRectF(ret.left(), ret.top() - 16 * texto, ret.width(), 14 * texto), Qt.AlignmentFlag.AlignCenter,
               titulo)
    for j in range(5):
        y = lo + (hi - lo) * j / 4
        q = pt(0, y)
        p.drawText(QRectF(q.x() - 46, q.y() - 7, 42, 14), Qt.AlignmentFlag.AlignRight, _n(y, 1))
    paleta = cores or [VERDE, AZUL, CIANO, QColor(240, 140, 60)]
    for k, (rot, y) in enumerate(series):
        p.setPen(QPen(paleta[k % len(paleta)], 1.5))
        p.drawPolyline(QPolygonF([pt(x, yy) for x, yy in zip(xs, y)]))
    for valor, txt in limites:
        p.setPen(QPen(VERMELHO, 1, Qt.PenStyle.DashLine))
        p.drawLine(pt(0, valor), pt(L, valor))
        p.drawText(pt(L, valor) + QPointF(4, 4), txt)
    if x_secao is not None:
        p.setPen(QPen(AMARELO, 1.5))
        p.drawLine(QPointF(pt(x_secao, 0).x(), ret.top()), QPointF(pt(x_secao, 0).x(), ret.bottom()))
        for k, (rot, y) in enumerate(series):
            yy = float(np.interp(x_secao, xs, y))
            p.setPen(paleta[k % len(paleta)])
            p.drawText(pt(x_secao, yy) + QPointF(4, -4), _n(yy, 2))
        p.setPen(BRANCO)
        p.drawText(QRectF(pt(x_secao, 0).x() - 50, ret.bottom() + 2, 100, 14), Qt.AlignmentFlag.AlignCenter,
                   f"x = {_n(x_secao, 0)} cm")
    p.setPen(BRANCO)
    p.drawText(QRectF(ret.left() - 60, ret.top(), 12, ret.height()), Qt.AlignmentFlag.AlignCenter, rotulo_y)


class AreaGrafica(QWidget):
    """A área preta da janela principal: a viga em elevação e o diagrama do item escolhido na árvore."""

    secaoEscolhida = Signal(float)

    def __init__(self, pai=None):
        super().__init__(pai)
        self.setObjectName("area_grafica")
        self.setMinimumSize(700, 420)
        self.viga = None
        self.res = None
        self.item = ""
        self.esc_diagrama = 1.0
        self.esc_texto = 1.0
        self.x_secao = None
        self.caso_elu = "ELU"

    def mostrar(self, viga, res, item):
        self.viga, self.res, self.item = viga, res, item
        if self.x_secao is None and viga is not None:
            self.x_secao = 0.5 * (viga.eixos[0] + viga.eixos[-1])
        self.update()

    def mousePressEvent(self, ev):
        if self.viga is None:
            return
        t = self._tela_viga()
        x = min(max(t.x_de(ev.position().x()), 0.0), self.viga.comprimento)
        self.x_secao = x
        self.secaoEscolhida.emit(x)
        self.update()

    def _tela_viga(self, topo: float | None = None) -> _Tela:
        v = self.viga
        w = self.width() * 0.62
        esq = (self.width() - w) / 2
        alt_px = min(80.0, max(30.0, w / v.comprimento * v.secao.h * 3))
        exag = alt_px / (w / v.comprimento * v.secao.h)
        y0 = 60.0 if topo is None else topo
        return _Tela(QRectF(esq, y0, w, alt_px), v.comprimento, v.secao.h, exag)

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), PRETO)
        v, r = self.viga, self.res
        if v is None:
            return
        tx = self.esc_texto
        p.setPen(VERMELHO)
        p.setFont(QFont("Consolas", int(14 * tx)))
        t = self._tela_viga()
        p.drawText(t.p(0, v.secao.h) + QPointF(0, -14), v.nome)
        cabos = v.cabos if self.item not in ("", "Esforços") else None
        _desenhar_viga(p, v, t, cabos, texto=tx, x_secao=self.x_secao if self.item else None)
        # seção transversal à direita (captura 01)
        sx = t.ret.right() + 40
        k = t.kv
        sec = QRectF(sx, t.ret.top(), v.secao.bw * k, v.secao.h * k)
        p.setPen(QPen(BRANCO, 1))
        p.drawRect(sec)
        p.setPen(VERDE)
        p.setFont(QFont("Consolas", max(6, int(8 * tx))))
        p.drawText(sec.bottomLeft() + QPointF(0, 14), _n(v.secao.bw, 0))
        p.drawText(sec.topRight() + QPointF(6, sec.height() / 2), _n(v.secao.h, 0))
        if r is None or not self.item:
            return
        caixa_alt = (self.height() - t.ret.bottom() - 190) / 2
        caixa1 = QRectF(t.ret.left(), t.ret.bottom() + 110, t.ret.width(), max(80.0, caixa_alt * self.esc_diagrama))
        caixa2 = QRectF(t.ret.left(), caixa1.bottom() + 50, t.ret.width(), caixa1.height())
        xs, L, xsec = r.x, v.comprimento, self.x_secao
        it = self.item
        if it == "Esforços":
            e = r.esforcos
            if self.caso_elu == "ELU":
                _desenhar_grafico(p, caixa1, xs, [("Md máx", r.md[0] / TF), ("Md mín", r.md[1] / TF)],
                                  "Esforços: ELU - Momento fletor (tf.m)", "M", tx, x_secao=xsec, comprimento=L,
                                  inverter=True)
                vsd = r.cortante["vsd"]
                _desenhar_grafico(p, caixa2, xs, [("Vsd", vsd / TF)], "Esforços: ELU - Cortante (tf)", "V", tx,
                                  x_secao=xsec, comprimento=L)
            else:
                _desenhar_grafico(p, caixa1, xs, [("Mg", e["mg"] / TF), ("Mq", (e["mq_max"] + e["mq_min"]) / TF)],
                                  "Esforços: característicos - Momento fletor (tf.m)", "M", tx, x_secao=xsec,
                                  comprimento=L, inverter=True)
                _desenhar_grafico(p, caixa2, xs, [("Vg", e["vg"] / TF), ("Vq", e["vq"] / TF)],
                                  "Esforços: característicos - Cortante (tf)", "V", tx, x_secao=xsec, comprimento=L)
        elif it == "Protensão - Força":
            _desenhar_grafico(p, caixa1, xs, [("P0", r.p0 / TF), ("P∞", r.pinf / TF)], "Protensão: força (tf)", "P",
                              tx, x_secao=xsec, comprimento=L)
            _desenhar_grafico(p, caixa2, xs, [("Mp∞ iso", r.mpinf_iso / TF), ("Mp∞ hiper", r.mpinf_hip / TF)],
                              "Protensão: momento (tf.m)", "Mp", tx, x_secao=xsec, comprimento=L, inverter=True)
        elif it == "Protensão - Traçado":
            for k, c in enumerate(v.cabos):
                zs = np.array([c.z(x) if c.x0 <= x <= c.x1 else np.nan for x in xs])
                _desenhar_grafico(p, caixa1, xs, [(c.nome, np.nan_to_num(zs, nan=float(np.nanmean(zs))))],
                                  f"Protensão: traçado do cabo {c.nome} (cm do fundo)", "z", tx, x_secao=xsec,
                                  comprimento=L)
                break
            _desenhar_grafico(p, caixa2, xs, [("ep", r.ep)], "Protensão: excentricidade da resultante (cm)", "ep", tx,
                              x_secao=xsec, comprimento=L)
        elif it in ("ELS-D", "ELS-F", "ELU-ATO"):
            res = "ELS-ATO" if it == "ELU-ATO" else it
            (tmax, tmin), (fmax, fmin) = r.tensoes[res]
            li, ls, lc, _c = r.limites[res]
            lim_s = [(lc, f"σc,lim = {_n(lc)} MPa")] + ([(ls, f"σt,lim = {_n(ls)} MPa")] if ls is not None else [])
            lim_i = [(lc, f"σc,lim = {_n(lc)} MPa")] + ([(li, f"σt,lim = {_n(li)} MPa")] if li is not None else [])
            _desenhar_grafico(p, caixa1, xs, [("máx", tmax), ("mín", tmin)], f"Protensão: {it} Fibras superiores (MPa)",
                              "σ", tx, lim_s, xsec, L)
            _desenhar_grafico(p, caixa2, xs, [("máx", fmax), ("mín", fmin)], f"Protensão: {it} Fibras inferiores (MPa)",
                              "σ", tx, lim_i, xsec, L)
        elif it == "ELS-W":
            (tmax, _), (fmax, _) = r.tensoes["ELS-F"]
            _desenhar_grafico(p, caixa1, xs, [("σ topo", tmax), ("σ fundo", fmax)],
                              "Protensão: ELS-W (frequente) - tração nas fibras (MPa)", "σ", tx, x_secao=xsec,
                              comprimento=L)
            p.setPen(AMARELO)
            p.drawText(caixa2.topLeft() + QPointF(0, 20), "Abertura de fissuras (wk) com a passiva detalhada: VP.4")
        elif it == "Armadura passiva":
            _desenhar_grafico(p, caixa1, xs, [("As,sup", np.maximum(r.as_sup, r.ato["As_sup"])),
                                              ("As,inf", np.maximum(r.as_inf, r.ato["As_inf"]))],
                              "Armadura passiva: As,sup e As,inf (cm²)", "As", tx, x_secao=xsec, comprimento=L)
            _desenhar_grafico(p, caixa2, xs, [("Asw", np.maximum(r.cortante["asw"], r.cortante["asw_min"]))],
                              "Armadura passiva: Asw (cm²/m)", "Asw", tx, x_secao=xsec, comprimento=L)


# ---------------------------------------------------------------------------------------------- cabos (VP.3)
class ElevacaoCabos(QWidget):
    """Elevação do editor de cabos (captura 03): a viga cheia, os cabos, os pontos (verdes, arrastáveis) e, só com o
    cabo selecionado (clique nele), os grips a cada 1/12 do vão (ciano), que arrastam o traçado suave."""

    alterado = Signal()
    secaoEscolhida = Signal(float)
    caboSelecionado = Signal(int)

    def __init__(self, viga: vpro.VigaVPro, cabos: list[vpro.Cabo], r_min: float, cobrimento: float, pai=None):
        super().__init__(pai)
        self.setObjectName("elevacao_cabos")
        self.setMinimumHeight(300)
        self.viga, self.cabos = viga, cabos
        self.atual = 0
        self.selecionado = False          # grips visíveis
        self.r_min, self.cobrimento = r_min, cobrimento
        self.x_secao = 0.5 * (viga.eixos[0] + viga.eixos[-1])
        self._arrasto = None               # ("ponto", i) | ("grip", x)
        self.setMouseTracking(True)

    def _tela(self) -> _Tela:
        v = self.viga
        w = self.width() - 30
        alt = min(self.height() * 0.4, 200.0)
        return _Tela(QRectF(15, self.height() * 0.12, w, alt), v.comprimento, v.secao.h, alt / (w / v.comprimento) /
                     v.secao.h)

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), PRETO)
        t = self._tela()
        _desenhar_viga(p, self.viga, t, self.cabos, self.atual if self.selecionado else None, preenchida=True,
                       x_secao=self.x_secao)
        if not self.cabos:
            return
        c = self.cabos[self.atual]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(VERDE))
        for pt in c.elevacao:
            q = t.p(pt.x, pt.z)
            p.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
        if self.selecionado:
            p.setBrush(QBrush(CIANO))
            for x in vpro.grips(self.viga):
                if c.x0 < x < c.x1:
                    q = t.p(x, c.z(x))
                    p.drawEllipse(q, 4.5, 4.5)

    def _perto(self, pos):
        t = self._tela()
        c = self.cabos[self.atual]
        for i, pt in enumerate(c.elevacao):
            q = t.p(pt.x, pt.z)
            if abs(q.x() - pos.x()) < 7 and abs(q.y() - pos.y()) < 7:
                return ("ponto", i)
        if self.selecionado:
            for x in vpro.grips(self.viga):
                q = t.p(x, c.z(x))
                if c.x0 < x < c.x1 and abs(q.x() - pos.x()) < 7 and abs(q.y() - pos.y()) < 7:
                    return ("grip", x)
        return None

    def mousePressEvent(self, ev):
        if not self.cabos:
            return
        pos = ev.position()
        alvo = self._perto(pos)
        if alvo is not None:
            self._arrasto = alvo
            return
        t = self._tela()
        x = t.x_de(pos.x())
        for k, c in enumerate(self.cabos):           # clique no cabo: seleciona e mostra os grips
            if c.x0 <= x <= c.x1 and abs(t.p(x, c.z(x)).y() - pos.y()) < 6:
                self.atual, self.selecionado = k, True
                self.caboSelecionado.emit(k)
                self.update()
                return
        self.selecionado = False
        self.x_secao = min(max(x, 0.0), self.viga.comprimento)
        self.secaoEscolhida.emit(self.x_secao)
        self.update()

    def mouseMoveEvent(self, ev):
        if self._arrasto is None:
            return
        t = self._tela()
        z = t.z_de(ev.position().y())
        c = self.cabos[self.atual]
        tipo, ref = self._arrasto
        if tipo == "grip":
            try:
                self.cabos[self.atual] = vpro.arrastar_grip(c, self.viga, ref, z, self.r_min, self.cobrimento)
            except vpro.ErroVPro:
                return
        else:
            z = min(max(z, self.cobrimento), self.viga.secao.h - self.cobrimento)
            pts = list(c.elevacao)
            pts[ref] = vpro.Ponto(pts[ref].x, round(z, 1), pts[ref].theta)
            self.cabos[self.atual] = vpro.Cabo(c.nome, c.n, c.cordoalha, c.protensao, c.placas, pts)
        self.alterado.emit()
        self.update()

    def mouseReleaseEvent(self, _ev):
        self._arrasto = None


class SecaoCabos(QWidget):
    """Seção transversal no x escolhido com as coordenadas do cabo (captura 03, alto à direita)."""

    def __init__(self, viga, pai=None):
        super().__init__(pai)
        self.viga, self.cabo, self.x = viga, None, 0.0
        self.setMinimumHeight(220)

    def mostrar(self, cabo, x):
        self.cabo, self.x = cabo, x
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), PRETO)
        v = self.viga
        k = min((self.height() - 70) / v.secao.h, (self.width() * 0.3) / v.secao.bw)
        sx, sy = self.width() * 0.3, 50
        p.setPen(VERMELHO)
        p.setFont(QFont("Consolas", 13))
        p.drawText(QPointF(self.width() * 0.25, 28), f"Seção: x = {_n(self.x, 1)} cm")
        p.setPen(QPen(BRANCO, 1))
        p.drawRect(QRectF(sx, sy, v.secao.bw * k, v.secao.h * k))
        p.setPen(VERDE)
        p.setFont(QFont("Consolas", 10))
        p.drawText(QPointF(sx + v.secao.bw * k / 2 - 8, sy + v.secao.h * k + 16), _n(v.secao.bw, 0))
        p.drawText(QPointF(sx + v.secao.bw * k + 8, sy + v.secao.h * k / 2), _n(v.secao.h, 0))
        if self.cabo is None or not (self.cabo.x0 <= self.x <= self.cabo.x1):
            return
        z = self.cabo.z(self.x)
        q = QPointF(sx + v.secao.bw * k / 2, sy + (v.secao.h - z) * k)
        p.setPen(QPen(AZUL, 1.5))
        p.drawRect(QRectF(q.x() - 5, q.y() - 5, 10, 10))
        p.setPen(VERDE)
        p.setFont(QFont("Consolas", 13))
        dz = (self.cabo.z(self.x + 0.5) - self.cabo.z(self.x - 0.5))
        tx = self.width() * 0.6
        p.drawText(QPointF(tx, 80), f"Coordenadas cabo {self.cabo.nome}:")
        p.drawText(QPointF(tx, 104), f"z = {_n(z, 1)} cm")
        p.drawText(QPointF(tx, 128), f"dz = {_n(math.degrees(math.atan(dz)), 1)}°")


class DialogoCabos(QDialog):
    """Editar › Protensão › Cabos (capturas 03–07): lista de cabos (+/−), nº de cordoalhas, cordoalha, protensão,
    placas, abas Elevação (Ponto, xi, zi, θy) e Planta (Ponto, xi, yi, θz, dy), copiar cabo, edição rápida por 3 e
    por 4 pontos, seção no x escolhido e a elevação com pontos e grips arrastáveis; Cancelar/Ok."""

    def __init__(self, viga: vpro.VigaVPro, r_min: float = vpro.R_MIN_PADRAO, cobrimento: float = vpro.Z_MIN,
                 pai=None):
        super().__init__(pai)
        self.setWindowTitle(f"Protensão ({viga.nome})")
        self.resize(1300, 760)
        self.viga = viga
        self.cabos = [vpro.copiar_cabo(c, c.nome) for c in viga.cabos]
        self._montando = False
        topo = QWidget()
        g = QHBoxLayout(topo)
        col = QVBoxLayout()
        bts = QHBoxLayout()
        self.b_mais, self.b_menos = QPushButton("+"), QPushButton("−")
        for b in (self.b_mais, self.b_menos):
            b.setFixedWidth(28)
            bts.addWidget(b)
        bts.addStretch(1)
        col.addLayout(bts)
        self.lista = QListWidget()
        self.lista.setObjectName("lista_cabos")
        self.lista.setFixedWidth(60)
        col.addWidget(self.lista)
        g.addLayout(col)
        meio = QVBoxLayout()
        form = QFormLayout()
        self.n = QSpinBox()
        self.n.setObjectName("n_cordoalhas")
        self.n.setRange(1, 60)
        self.cordoalha = QComboBox()
        self.cordoalha.addItems(list(vpro.CORDOALHAS))
        self.protensao = QComboBox()
        self.protensao.addItems(list(vpro.PROTENSAO))
        self.placas = QComboBox()
        self.placas.addItems(list(vpro.PLACAS))
        form.addRow("nº cordoalhas:", self.n)
        form.addRow("Cordoalha:", self.cordoalha)
        form.addRow("Protensão:", self.protensao)
        form.addRow("Placas:", self.placas)
        linha = QHBoxLayout()
        linha.addLayout(form)
        rap = QVBoxLayout()
        self.b_copiar = QPushButton("Copiar cabo")
        self.b_3 = QPushButton("1 ⌒ 3")
        self.b_3.setToolTip("Edição rápida por 3 pontos: pontas e ponto baixo no meio do vão")
        self.b_4 = QPushButton("1 ⌒ 4")
        self.b_4.setToolTip("Edição rápida por 4 pontos: pontas e dois pontos baixos")
        for b in (self.b_copiar, self.b_3, self.b_4):
            rap.addWidget(b)
        linha.addLayout(rap)
        meio.addLayout(linha)
        self.abas = QTabWidget()
        self.tab_elev = QTableWidget(0, 4)
        self.tab_elev.setObjectName("tabela_elevacao")
        self.tab_elev.setHorizontalHeaderLabels(["Ponto", "xi (cm)", "zi (cm)", "θy (°)"])
        self.tab_planta = QTableWidget(0, 5)
        self.tab_planta.setHorizontalHeaderLabels(["Ponto", "xi (cm)", "yi (cm)", "θz (°)", "dy (°)"])
        for tab in (self.tab_elev, self.tab_planta):
            tab.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            tab.verticalHeader().setVisible(False)
        w_elev = QWidget()
        le = QHBoxLayout(w_elev)
        be = QVBoxLayout()
        self.b_pt_mais, self.b_pt_menos = QPushButton("+"), QPushButton("−")
        for b in (self.b_pt_mais, self.b_pt_menos):
            b.setFixedWidth(28)
            be.addWidget(b)
        be.addStretch(1)
        le.addLayout(be)
        le.addWidget(self.tab_elev)
        self.abas.addTab(w_elev, "Elevação")
        self.abas.addTab(self.tab_planta, "Planta")
        meio.addWidget(self.abas)
        g.addLayout(meio, 1)
        self.secao = SecaoCabos(viga)
        g.addWidget(self.secao, 2)
        self.elev = ElevacaoCabos(viga, self.cabos, r_min, cobrimento)
        corpo = QSplitter(Qt.Orientation.Vertical)
        corpo.addWidget(topo)
        corpo.addWidget(self.elev)
        corpo.setSizes([320, 420])
        lay = QVBoxLayout(self)
        lay.addWidget(corpo)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok)
        bb.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        # ligações
        self.lista.currentRowChanged.connect(self._escolher)
        self.b_mais.clicked.connect(self._novo)
        self.b_menos.clicked.connect(self._remover)
        self.b_copiar.clicked.connect(self._copiar)
        self.b_3.clicked.connect(lambda: self._rapido(3))
        self.b_4.clicked.connect(lambda: self._rapido(4))
        self.b_pt_mais.clicked.connect(self._ponto_mais)
        self.b_pt_menos.clicked.connect(self._ponto_menos)
        for w in (self.n,):
            w.valueChanged.connect(self._propriedades)
        for w in (self.cordoalha, self.protensao, self.placas):
            w.currentIndexChanged.connect(self._propriedades)
        self.tab_elev.itemChanged.connect(self._tabela_editada)
        self.elev.alterado.connect(self._do_desenho)
        self.elev.secaoEscolhida.connect(lambda x: self.secao.mostrar(self._cabo, x))
        self.elev.caboSelecionado.connect(self.lista.setCurrentRow)
        self._recarregar_lista(0)

    @property
    def _cabo(self) -> vpro.Cabo:
        return self.cabos[self.elev.atual]

    def _recarregar_lista(self, linha: int):
        self.lista.blockSignals(True)
        self.lista.clear()
        self.lista.addItems([c.nome for c in self.cabos])
        self.lista.blockSignals(False)
        self.lista.setCurrentRow(min(linha, len(self.cabos) - 1))
        self._escolher(self.lista.currentRow())

    def _escolher(self, k: int):
        if k < 0:
            return
        self.elev.atual = k
        c = self.cabos[k]
        self._montando = True
        self.n.setValue(c.n)
        self.cordoalha.setCurrentText(c.cordoalha)
        self.protensao.setCurrentText(c.protensao)
        self.placas.setCurrentText(c.placas)
        self._encher_tabela()
        self._montando = False
        self.secao.mostrar(c, self.elev.x_secao)
        self.elev.update()

    def _encher_tabela(self):
        c = self._cabo
        self.tab_elev.blockSignals(True)
        self.tab_elev.setRowCount(len(c.elevacao))
        self.tab_planta.setRowCount(len(c.elevacao))
        for i, pt in enumerate(c.elevacao):
            for j, val in enumerate((str(i + 1), _n(pt.x, 1), _n(pt.z, 1), _n(pt.theta, 2))):
                it = QTableWidgetItem(val)
                if j == 0:
                    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.tab_elev.setItem(i, j, it)
            for j, val in enumerate((str(i + 1), _n(pt.x, 1), "0", "0", "0")):
                self.tab_planta.setItem(i, j, QTableWidgetItem(val))
        self.tab_elev.blockSignals(False)

    def _tabela_editada(self, _it):
        pts = []
        try:
            for i in range(self.tab_elev.rowCount()):
                x, z, th = (float(self.tab_elev.item(i, j).text().replace(",", ".")) for j in (1, 2, 3))
                pts.append(vpro.Ponto(x, z, th))
            c = vpro.Cabo(self._cabo.nome, self._cabo.n, self._cabo.cordoalha, self._cabo.protensao,
                          self._cabo.placas, pts)
            c.validar(self.viga.secao.h)
        except (ValueError, AttributeError, vpro.ErroVPro):
            return
        self.cabos[self.elev.atual] = c
        self.secao.mostrar(c, self.elev.x_secao)
        self.elev.update()

    def _do_desenho(self):
        self._encher_tabela()
        self.secao.mostrar(self._cabo, self.elev.x_secao)

    def _propriedades(self, *_):
        if self._montando:
            return
        c = self._cabo
        self.cabos[self.elev.atual] = vpro.Cabo(c.nome, self.n.value(), self.cordoalha.currentText(),
                                                self.protensao.currentText(), self.placas.currentText(),
                                                list(c.elevacao))

    def _nome_livre(self) -> str:
        k = 1
        nomes = {c.nome for c in self.cabos}
        while f"C{k}" in nomes:
            k += 1
        return f"C{k}"

    def _novo(self):
        self.cabos.append(vpro.cabo_padrao(self.viga, self._nome_livre()))
        self._recarregar_lista(len(self.cabos) - 1)

    def _remover(self):
        if len(self.cabos) > 1:
            del self.cabos[self.elev.atual]
            self._recarregar_lista(max(0, self.elev.atual - 1))

    def _copiar(self):
        self.cabos.append(vpro.copiar_cabo(self._cabo, self._nome_livre()))
        self._recarregar_lista(len(self.cabos) - 1)

    def _rapido(self, n_pontos: int):
        c = self._cabo
        yc = round(c.elevacao[0].z, 1)
        if n_pontos == 3:
            novo = vpro.rapido_3_pontos(self.viga, c.nome, yc, vpro.COBRIMENTO_CABO, c.n)
        else:
            novo = vpro.cabo_padrao(self.viga, c.nome, c.n)
        self.cabos[self.elev.atual] = vpro.Cabo(c.nome, c.n, c.cordoalha, c.protensao, c.placas, novo.elevacao)
        self._escolher(self.elev.atual)

    def _ponto_mais(self):
        c = self._cabo
        i = max(self.tab_elev.currentRow(), 0)
        i = min(i, len(c.elevacao) - 2)
        a, b = c.elevacao[i], c.elevacao[i + 1]
        x = 0.5 * (a.x + b.x)
        pts = list(c.elevacao)
        pts.insert(i + 1, vpro.Ponto(round(x, 1), round(c.z(x), 1), 0.0))
        self.cabos[self.elev.atual] = vpro.Cabo(c.nome, c.n, c.cordoalha, c.protensao, c.placas, pts)
        self._escolher(self.elev.atual)

    def _ponto_menos(self):
        c = self._cabo
        i = self.tab_elev.currentRow()
        if len(c.elevacao) > 2 and 0 <= i < len(c.elevacao):
            pts = list(c.elevacao)
            del pts[i]
            self.cabos[self.elev.atual] = vpro.Cabo(c.nome, c.n, c.cordoalha, c.protensao, c.placas, pts)
            self._escolher(self.elev.atual)


class DialogoEtapas(QDialog):
    """Editar › Protensão › Etapas (captura 08): Etapa, PP (%), fck (%) e uma coluna por cabo."""

    def __init__(self, viga: vpro.VigaVPro, pai=None):
        super().__init__(pai)
        self.setWindowTitle(f"Etapas ({viga.nome})")
        self.viga = viga
        nomes = [c.nome for c in viga.cabos]
        self.tab = QTableWidget(0, 3 + len(nomes))
        self.tab.setObjectName("tabela_etapas")
        self.tab.setHorizontalHeaderLabels(["Etapa", "PP (%)", "fck (%)"] + nomes)
        self.tab.verticalHeader().setVisible(False)
        for et in viga.etapas:
            self._linha(et)
        bts = QHBoxLayout()
        mais, menos = QPushButton("+"), QPushButton("−")
        mais.clicked.connect(lambda: self._linha(vpro.Etapa(100.0, 100.0, ())))
        menos.clicked.connect(lambda: self.tab.setRowCount(max(1, self.tab.rowCount() - 1)))
        bts.addWidget(mais)
        bts.addWidget(menos)
        bts.addStretch(1)
        lay = QVBoxLayout(self)
        lay.addLayout(bts)
        lay.addWidget(self.tab)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.resize(520, 300)

    def _linha(self, et: vpro.Etapa):
        i = self.tab.rowCount()
        self.tab.insertRow(i)
        primeira = i == 0
        for j, val in enumerate((str(i + 1), _n(et.pp, 0), _n(et.fck, 0))):
            self.tab.setItem(i, j, QTableWidgetItem(val))
        for k, c in enumerate(self.viga.cabos):
            it = QTableWidgetItem()
            marcado = c.nome in et.cabos or (primeira and not et.cabos)
            it.setCheckState(Qt.CheckState.Checked if marcado else Qt.CheckState.Unchecked)
            self.tab.setItem(i, 3 + k, it)

    def etapas(self) -> list[vpro.Etapa]:
        sai = []
        for i in range(self.tab.rowCount()):
            pp = float(self.tab.item(i, 1).text().replace(",", "."))
            fck = float(self.tab.item(i, 2).text().replace(",", "."))
            cabos = tuple(c.nome for k, c in enumerate(self.viga.cabos)
                          if self.tab.item(i, 3 + k).checkState() == Qt.CheckState.Checked)
            sai.append(vpro.Etapa(pp, fck, cabos))
        return sai


class DialogoSecoes(QDialog):
    """Editar › Protensão › Seções (captura 09): Seção, x (cm), +/−."""

    def __init__(self, viga: vpro.VigaVPro, pai=None):
        super().__init__(pai)
        self.setWindowTitle(f"Seções ({viga.nome})")
        self.tab = QTableWidget(len(viga.secoes), 2)
        self.tab.setObjectName("tabela_secoes")
        self.tab.setHorizontalHeaderLabels(["Seção", "x (cm)"])
        self.tab.verticalHeader().setVisible(False)
        for i, x in enumerate(viga.secoes):
            self.tab.setItem(i, 0, QTableWidgetItem(str(i + 1)))
            self.tab.setItem(i, 1, QTableWidgetItem(_n(x, 1)))
        bts = QHBoxLayout()
        mais, menos = QPushButton("+"), QPushButton("−")
        mais.clicked.connect(self._mais)
        menos.clicked.connect(lambda: self.tab.removeRow(self.tab.currentRow()) if self.tab.rowCount() > 1 else None)
        bts.addWidget(mais)
        bts.addWidget(menos)
        bts.addStretch(1)
        lay = QVBoxLayout(self)
        lay.addLayout(bts)
        lay.addWidget(self.tab)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _mais(self):
        i = self.tab.rowCount()
        self.tab.insertRow(i)
        self.tab.setItem(i, 0, QTableWidgetItem(str(i + 1)))
        self.tab.setItem(i, 1, QTableWidgetItem("0"))

    def secoes(self) -> list[float]:
        xs = []
        for i in range(self.tab.rowCount()):
            try:
                xs.append(float(self.tab.item(i, 1).text().replace(",", ".")))
            except (ValueError, AttributeError):
                continue
        return sorted(set(xs))


# ---------------------------------------------------------------------------------------------- resultados (VP.4)
class QuadroTensao(QWidget):
    """Tensão = P/Ac + Mp/W + Ms/W (captura 10): quatro diagramas lineares na altura, tração azul e compressão
    vermelha, com os valores das fibras."""

    def __init__(self, pai=None):
        super().__init__(pai)
        self.setMinimumSize(440, 240)
        self.c = None

    def mostrar(self, comp: dict):
        self.c = comp
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(255, 255, 255))
        if self.c is None:
            return
        c = self.c
        partes = [("Tensão", c["sigma"]), ("P/Ac", (c["P/Ac"], c["P/Ac"])), ("Mp/W", c["Mp/W"]), ("Ms/W", c["Ms/W"])]
        esc = max(1e-6, max(abs(v) for _n_, par in partes for v in par))
        w = self.width() / 4.0
        topo, base = 70.0, self.height() - 50.0
        p.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        for k, (nome, (s_top, s_fun)) in enumerate(partes):
            cx = w * k + w / 2
            p.setPen(QColor(0, 0, 0))
            p.drawText(QRectF(w * k, 30, w, 20), Qt.AlignmentFlag.AlignCenter, nome)
            if k:
                p.drawText(QRectF(w * k - 10, 30, 20, 20), Qt.AlignmentFlag.AlignCenter, "=" if k == 1 else "+")
            meia = w * 0.32
            def cor(sig):
                return QColor(220, 120, 120, 150) if sig < 0 else QColor(120, 120, 220, 150)
            a, b = QPointF(cx + s_top / esc * meia, topo), QPointF(cx + s_fun / esc * meia, base)
            p.setPen(QPen(QColor(0, 0, 0), 1))
            if s_top * s_fun < 0:            # muda de sinal na altura: compressão vermelha, tração azul
                y0 = topo + (base - topo) * s_top / (s_top - s_fun)
                p.setBrush(QBrush(cor(s_top)))
                p.drawPolygon(QPolygonF([QPointF(cx, topo), a, QPointF(cx, y0)]))
                p.setBrush(QBrush(cor(s_fun)))
                p.drawPolygon(QPolygonF([QPointF(cx, y0), b, QPointF(cx, base)]))
            else:
                p.setBrush(QBrush(cor(s_top + s_fun)))
                p.drawPolygon(QPolygonF([QPointF(cx, topo), a, b, QPointF(cx, base)]))
            p.setFont(QFont("Segoe UI", 8))
            p.setPen(QColor(170, 40, 40) if s_top < 0 else QColor(60, 60, 170))
            p.drawText(QRectF(cx - 40, topo - 18, 80, 14), Qt.AlignmentFlag.AlignCenter, _n(s_top))
            p.setPen(QColor(170, 40, 40) if s_fun < 0 else QColor(60, 60, 170))
            p.drawText(QRectF(cx - 40, base + 4, 80, 14), Qt.AlignmentFlag.AlignCenter, _n(s_fun))
            p.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        p.setFont(QFont("Segoe UI", 8))
        p.setPen(QColor(0, 0, 0))
        p.drawText(QRectF(0, self.height() - 20, self.width() - 10, 16), Qt.AlignmentFlag.AlignRight, "Unidade: MPa")


class DialogoTensao(QDialog):
    """Resultados › Tensão (captura 10): Viga, Seção, Res., Caso; o quadro das parcelas e o resumo P, Ns, Mp, Ms, Ac,
    Wi, Ws."""

    def __init__(self, res: vpro.ResultadoVPro, pai=None):
        super().__init__(pai)
        self.setWindowTitle("Resultados - Tensões")
        self.r = res
        self.viga = QComboBox()
        self.viga.addItem(res.viga.nome)
        self.secao = QComboBox()
        self.secao.setObjectName("secao")
        for x in res.viga.secoes:
            self.secao.addItem(f"x = {_n(x, 1)} cm", x)
        self.secao.setCurrentIndex(len(res.viga.secoes) // 2)
        self.res = QComboBox()
        self.res.setObjectName("res")
        self.res.addItems(["ELS-D", "ELS-F", "ELS-ATO"])
        self.caso = QComboBox()
        self.caso.setObjectName("caso")
        g1 = QGroupBox()
        f1 = QFormLayout(g1)
        f1.addRow("Viga:", self.viga)
        f1.addRow("Seção:", self.secao)
        g2 = QGroupBox("Combinação")
        f2 = QFormLayout(g2)
        f2.addRow("Res.:", self.res)
        f2.addRow("Caso:", self.caso)
        topo = QHBoxLayout()
        topo.addWidget(g1)
        topo.addWidget(g2, 1)
        self.quadro = QuadroTensao()
        self.resumo = QLabel()
        self.resumo.setObjectName("resumo")
        self.resumo.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.resumo.setMinimumWidth(170)
        meio = QHBoxLayout()
        meio.addWidget(self.quadro, 1)
        meio.addWidget(self.resumo)
        lay = QVBoxLayout(self)
        lay.addLayout(topo)
        lay.addLayout(meio)
        ok = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        ok.accepted.connect(self.accept)
        lay.addWidget(ok)
        self.res.currentIndexChanged.connect(self._casos)
        self.secao.currentIndexChanged.connect(self._mostrar)
        self.caso.currentIndexChanged.connect(self._mostrar)
        self._casos()
        self.resize(780, 420)

    def _casos(self):
        self.caso.blockSignals(True)
        self.caso.clear()
        res = self.res.currentText()
        if res == "ELS-ATO":
            self.caso.addItems([f"Etapa {i + 1}" for i in range(len(self.r.etapas_ato))])
        else:
            nome = "CQPERM" if res == "ELS-D" else "CFREQ"
            psi = self.r.par.psi2 if res == "ELS-D" else self.r.par.psi1
            self.caso.addItems([f"1 - {nome}: G + {_n(psi, 1)}·Q", f"2 - {nome}: G + {_n(psi, 1)}·Q (Q negativo)"])
        self.caso.blockSignals(False)
        self._mostrar()

    def _mostrar(self, *_):
        x = self.secao.currentData()
        c = self.r.componentes(x, self.res.currentText(), max(self.caso.currentIndex(), 0))
        self.quadro.mostrar(c)
        self.resumo.setText(
            f"P<sub>iso</sub> = {_n(c['P_iso'] / TF)} tf<br>P<sub>hiper</sub> = 0 tf<br>P = {_n(c['P'] / TF)} tf<br>"
            f"N<sub>s</sub> = {_n(c['Ns'] / TF)} tf<br>M<sub>p,iso</sub> = {_n(c['Mp_iso'] / TF)} tf.m<br>"
            f"M<sub>p,hiper</sub> = {_n(c['Mp_hiper'] / TF)} tf.m<br>M<sub>s</sub> = {_n(c['Ms'] / TF)} tf.m<br>"
            f"A<sub>c</sub> = {_n(c['Ac'], 5)} m²<br>W<sub>i</sub> = {_n(c['Wi'], 5)} m³<br>"
            f"W<sub>s</sub> = {_n(c['Ws'], 5)} m³")


class DialogoTabela(QDialog):
    """Resultados › Flexão (abas As,inf, As,sup e ELU-ATO), Cisalhamento e Protensão (capturas 12–16): uma linha
    por seção, com as colunas do V-PRO."""

    def __init__(self, titulo: str, abas: list[tuple[str, list[str], list[list[str]]]], pai=None):
        super().__init__(pai)
        self.setWindowTitle(titulo)
        lay = QVBoxLayout(self)
        self.tabelas = []
        if len(abas) > 1:
            t = QTabWidget()
            lay.addWidget(t)
        for nome, cab, linhas in abas:
            tab = QTableWidget(len(linhas), len(cab))
            tab.setObjectName(f"tabela_{nome}")
            tab.setHorizontalHeaderLabels(cab)
            tab.verticalHeader().setVisible(False)
            tab.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            for i, linha in enumerate(linhas):
                for j, val in enumerate(linha):
                    it = QTableWidgetItem(val)
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    tab.setItem(i, j, it)
            tab.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            self.tabelas.append(tab)
            if len(abas) > 1:
                t.addTab(tab, nome)
            else:
                lay.addWidget(tab)
        ok = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        ok.accepted.connect(self.accept)
        lay.addWidget(ok)
        self.resize(900, 420)


def tabelas_flexao(r: vpro.ResultadoVPro) -> list:
    sec = r.viga.secao
    d = sec.h - r.par.dl
    cab = ["x (cm)", "bw (cm)", "d (cm)", "bf (cm)", "hf (cm)", "Msd (tf.m)", "As (cm²)", "As' (cm²)", "xLN (cm)",
           "MRd (tf.m)"]
    inf, sup, ato = [], [], []
    for s in r.secoes:
        base = [_n(s["x"], 1), _n(sec.bw, 1), _n(d, 1), _n(sec.bf, 1), _n(sec.hf, 1)]
        inf.append(base + [_n(s["Msd_max"] / TF), _n(s["As_inf"], 3), "0,000", _n(s["xLN"], 1), _n(s["MRd"] / TF)])
        sup.append(base + [_n(s["Msd_min"] / TF), _n(s["As_sup"], 3), "0,000", _n(s["xLN"], 1), _n(s["MRd"] / TF)])
        a = s["ATO"]
        ato.append([_n(s["x"], 1), _n(a["gP0"] / TF), _n(a["gMp0"] / TF), "0,00", _n(a["Ms"] / TF), _n(a["sigma_i"]),
                    _n(a["sigma_s"]), _n(a["Rtd"] / TF), _n(a["As_inf"], 3), _n(a["As_sup"], 3)])
    cab_ato = ["x (cm)", "γp·P0 (tf)", "γp·Mp0 (tf.m)", "Ns (tf)", "Ms (tf.m)", "σc,i (MPa)", "σc,s (MPa)",
               "Rtd (tf)", "As,inf (cm²)", "As,sup (cm²)"]
    return [("As,inf", cab, inf), ("As,sup", cab, sup), ("ELU-ATO", cab_ato, ato)]


def tabela_cisalhamento(r: vpro.ResultadoVPro) -> list:
    sec = r.viga.secao
    d = sec.h - r.par.dl
    cab = ["x (cm)", "bw (cm)", "d (cm)", "Vsd (tf)", "Vpd (tf)", "VRd2 (tf)", "M0 (tf.m)", "Msd,max (tf.m)",
           "Vc0 (tf)", "Vc (tf)", "Asw/s (cm²/m)"]
    linhas = []
    for s in r.secoes:
        c = s["CORT"]
        linhas.append([_n(s["x"], 1), _n(sec.bw, 1), _n(d, 1), _n(c["vsd"] / TF), _n(c["vpd"] / TF),
                       _n(c["vrd2"] / TF), _n(c["m0"] / TF), _n(c["msd_max"] / TF), _n(c["vc0"] / TF),
                       _n(c["vc"] / TF), _n(c["asw"], 2)])
    return [("Cisalhamento", cab, linhas)]


def tabela_protensao(r: vpro.ResultadoVPro) -> list:
    cab = ["x (cm)", "ep (cm)", "P0 (tf)", "P∞ (tf)", "MP0 (tf.m)", "MP∞ (tf.m)"]
    linhas = [[_n(s["x"], 1), _n(s["ep"], 1), _n(s["P0"] / TF), _n(s["Pinf"] / TF), _n(s["MP0"] / TF),
               _n(s["MPinf"] / TF)] for s in r.secoes]
    return [("Protensão", cab, linhas)]


# ---------------------------------------------------------------------------------------------- janela principal
class JanelaDetalhePassiva(QDialog):
    """O detalhamento da passiva gerado pelo botão (o mesmo documento «armadura_viga» das vigas do Estructo)."""

    def __init__(self, doc, pai=None):
        super().__init__(pai)
        from estructo_ui.desenho2d.documento_vista import VistaDocumento
        self.setWindowTitle(f"Armadura passiva - {doc.nome}")
        self.documento = doc
        self.vista = VistaDocumento(doc)
        lay = QVBoxLayout(self)
        lay.addWidget(self.vista)
        self.resize(1200, 700)


class JanelaCalculadoraVPro(QMainWindow):
    """A janela principal (captura 01). `passiva`: {"entrada", "esforco", "par"} da viga do modelo para o botão
    «Detalhar armadura passiva» (VP.5); sem ele (avulsa), os sintetizados pelo motor."""

    def __init__(self, viga: vpro.VigaVPro, pai=None, passiva: dict | None = None):
        super().__init__(pai)
        self.viga = viga
        self.passiva = passiva or {}
        self.detalhe = None
        self.par = vpro.parametros_vpro()
        self.r_min, self.cobrimento = vpro.R_MIN_PADRAO, vpro.Z_MIN
        self.res = None
        self.erro = None
        self.setWindowTitle(f"Viga protendida - {viga.nome}")
        self.resize(1400, 820)
        self._menus()
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("arvore")
        self.arvore.setHeaderHidden(True)
        self.arvore.setFixedWidth(180)
        raiz = QTreeWidgetItem([viga.nome])
        self.itens = {}
        for nome in ITENS:
            it = QTreeWidgetItem([nome])
            raiz.addChild(it)
            self.itens[nome] = it
        self.arvore.addTopLevelItem(raiz)
        raiz.setExpanded(True)
        self.area = AreaGrafica()
        self.caso_elu = QComboBox()
        self.caso_elu.setObjectName("caso_elu")
        self.caso_elu.addItems(["ELU", "Característicos"])
        barra_caso = QHBoxLayout()
        barra_caso.addWidget(QLabel("Caso ELU:"))
        barra_caso.addWidget(self.caso_elu)
        barra_caso.addStretch(1)
        self.sl_diag, self.sl_texto = QSlider(Qt.Orientation.Horizontal), QSlider(Qt.Orientation.Horizontal)
        for s_ in (self.sl_diag, self.sl_texto):
            s_.setRange(50, 200)
            s_.setValue(100)
            s_.setFixedWidth(90)
        base = QHBoxLayout()
        self.estado = QLabel()
        self.estado.setObjectName("estado")
        base.addWidget(self.estado, 1)
        base.addWidget(QLabel("Esc. Diagrama:"))
        base.addWidget(self.sl_diag)
        base.addWidget(QLabel("Esc. Texto:"))
        base.addWidget(self.sl_texto)
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addLayout(barra_caso)
        ld.addWidget(self.area, 1)
        corpo = QSplitter()
        corpo.addWidget(self.arvore)
        corpo.addWidget(direita)
        corpo.setStretchFactor(1, 1)
        central = QWidget()
        lc = QVBoxLayout(central)
        lc.addWidget(corpo, 1)
        lc.addLayout(base)
        self.setCentralWidget(central)
        self.arvore.currentItemChanged.connect(self._item)
        self.caso_elu.currentTextChanged.connect(self._caso)
        self.sl_diag.valueChanged.connect(self._escalas)
        self.sl_texto.valueChanged.connect(self._escalas)
        self.recalcular()

    # ---- menus e barra (captura 01)
    def _menus(self):
        mb = self.menuBar()
        arq = mb.addMenu("Arquivo")
        self.a_fechar = QAction("Fechar", self)
        self.a_fechar.triggered.connect(self.close)
        arq.addAction(self.a_fechar)
        ed = mb.addMenu("Editar")
        prot = ed.addMenu("Protensão")
        self.a_cabos = QAction("Cabos", self)
        self.a_etapas = QAction("Etapas", self)
        self.a_secoes = QAction("Seções", self)
        self.a_criterios = QAction("Critérios (raio mínimo e cobrimento do cabo)", self)
        for a in (self.a_cabos, self.a_etapas, self.a_secoes):
            prot.addAction(a)
        ed.addAction(self.a_criterios)
        resm = mb.addMenu("Resultados")
        self.a_tensao = QAction("Tensão", self)
        self.a_flexao = QAction("Dimensionamento - Flexão", self)
        self.a_cis = QAction("Dimensionamento - Cisalhamento", self)
        self.a_prot = QAction("Protensão", self)
        for a in (self.a_tensao, self.a_flexao, self.a_cis, self.a_prot):
            resm.addAction(a)
        self.a_detalhar = QAction("Detalhar armadura passiva", self)
        self.a_detalhar.setObjectName("detalhar_passiva")
        self.a_detalhar.setToolTip("Gera o detalhamento da armadura passiva no padrão das vigas do Estructo, com o As "
                                   "desta calculadora (ELU com a ativa e a armadura do ato)")
        resm.addSeparator()
        resm.addAction(self.a_detalhar)
        tb = QToolBar("Viga protendida")
        tb.setObjectName("barra_vpro")
        for a, t in ((self.a_cabos, "Cabos"), (self.a_tensao, "σ"), (self.a_flexao, "As"), (self.a_cis, "Asw"),
                     (self.a_prot, "P"), (self.a_detalhar, "Detalhar passiva")):
            b = QAction(t, self)
            b.setToolTip(a.text())
            b.triggered.connect(a.trigger)
            tb.addAction(b)
        self.addToolBar(tb)
        self.a_cabos.triggered.connect(self.editar_cabos)
        self.a_etapas.triggered.connect(self.editar_etapas)
        self.a_secoes.triggered.connect(self.editar_secoes)
        self.a_criterios.triggered.connect(self.editar_criterios)
        self.a_tensao.triggered.connect(lambda: DialogoTensao(self.res, self).exec() if self.res else None)
        self.a_flexao.triggered.connect(lambda: self._tabela("Resultados - Flexão", tabelas_flexao))
        self.a_cis.triggered.connect(lambda: self._tabela("Resultados - Cisalhamento", tabela_cisalhamento))
        self.a_prot.triggered.connect(lambda: self._tabela("Resultados - Protensão", tabela_protensao))
        self.a_detalhar.triggered.connect(self.detalhar_passiva)

    def _tabela(self, titulo, f):
        if self.res is not None:
            DialogoTabela(titulo, f(self.res), self).exec()

    # ---- cálculo
    def recalcular(self):
        try:
            self.res = vpro.calcular(self.viga, self.par)
            self.erro = None
        except (vpro.ErroVPro, ValueError) as erro:
            self.res, self.erro = None, str(erro)
        self._pintar_arvore()
        item = self.arvore.currentItem()
        self.area.mostrar(self.viga, self.res, item.text(0) if item and item.text(0) in ITENS else "")

    def _pintar_arvore(self):
        ok = dict(self.res.verificacoes()) if self.res else {}
        mapa = {"ELS-D": "ELS-D", "ELS-F": "ELS-F", "ELU-ATO": "ELS-ATO"}
        for nome, it in self.itens.items():
            falha = self.res is None or (nome in mapa and not ok.get(mapa[nome], True)) or \
                (nome == "Armadura passiva" and not ok.get("Cisalhamento", True))
            it.setForeground(0, QBrush(QColor(200, 0, 0) if falha else QColor(0, 0, 0)))
        if self.erro:
            self.estado.setText(f"Erro: {self.erro}")
        else:
            falhas = [n for n, o in ok.items() if not o]
            self.estado.setText("Atende a todas as verificações." if not falhas else
                                "Não atende: " + ", ".join(falhas))

    def _item(self, it, _ant=None):
        nome = it.text(0) if it is not None and it.text(0) in ITENS else ""
        self.area.mostrar(self.viga, self.res, nome)

    def _caso(self, texto):
        self.area.caso_elu = texto
        self.area.update()

    def _escalas(self, *_):
        self.area.esc_diagrama = self.sl_diag.value() / 100.0
        self.area.esc_texto = self.sl_texto.value() / 100.0
        self.area.update()

    # ---- edição
    def editar_cabos(self):
        d = DialogoCabos(self.viga, self.r_min, self.cobrimento, self)
        if d.exec():
            self.aplicar_cabos(d.cabos)

    def aplicar_cabos(self, cabos):
        self.viga.cabos = [vpro.copiar_cabo(c, c.nome) for c in cabos]
        nomes = {c.nome for c in cabos}
        self.viga.etapas = [vpro.Etapa(e.pp, e.fck, tuple(n for n in e.cabos if n in nomes)) for e in self.viga.etapas]
        self.recalcular()

    def editar_etapas(self):
        d = DialogoEtapas(self.viga, self)
        if d.exec():
            try:
                self.viga.etapas = d.etapas()
            except (ValueError, AttributeError):
                QMessageBox.warning(self, "Etapas", "Valores inválidos na tabela de etapas.")
                return
            self.recalcular()

    def editar_secoes(self):
        d = DialogoSecoes(self.viga, self)
        if d.exec():
            xs = [x for x in d.secoes() if 0.0 <= x <= self.viga.comprimento]
            if xs:
                self.viga.secoes = xs
                self.recalcular()

    def editar_criterios(self):
        d = QDialog(self)
        d.setWindowTitle("Critérios do cabo")
        f = QFormLayout(d)
        r = QDoubleSpinBox()
        r.setRange(50.0, 5000.0)
        r.setValue(self.r_min / 100.0 * 100.0)
        r.setSuffix(" cm")
        c = QDoubleSpinBox()
        c.setRange(2.0, 20.0)
        c.setValue(self.cobrimento)
        c.setSuffix(" cm")
        f.addRow("Raio mínimo da cordoalha:", r)
        f.addRow("Cobrimento (eixo do cabo à face):", c)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        f.addRow(bb)
        if d.exec():
            self.r_min, self.cobrimento = r.value(), c.value()

    def detalhar_passiva(self):
        if self.res is None:
            QMessageBox.warning(self, "Detalhar armadura passiva", self.erro or "Sem resultado.")
            return
        from estructo.aplicacoes import viga_desenho as vd
        try:
            dim, arm = vpro.detalhar_passiva(self.res, **self.passiva)
            doc = vd.documento(dim, arm, self.viga.nome)
        except ValueError as erro:
            QMessageBox.warning(self, "Detalhar armadura passiva", str(erro))
            return
        self.detalhe = JanelaDetalhePassiva(doc, self)
        self.detalhe.show()
