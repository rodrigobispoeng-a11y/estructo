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
from dataclasses import replace

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QGroupBox, QHBoxLayout, QHeaderView, QLabel, QListWidget, QMainWindow,
                               QMessageBox, QPushButton, QSlider, QSpinBox, QSplitter, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QTabWidget, QToolBar, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from estructo.protensao import vpro
from estructo_ui.janelas.cenas_calculadoras import viga_vpro
from estructo_ui.janelas.esquema_3d import ComEsquema3D, Esquema3D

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


class AreaGrafica(ComEsquema3D, QWidget):
    """A área preta da janela principal, como o V-PRO (capturas 01, 02, 17–22): a viga em verdadeira grandeza, pequena,
    no alto, com a seção à direita e as cotas; abaixo, os diagramas do item da árvore, da largura da viga, com a
    grade nas seções, a linha amarela da seção escolhida e o «x = … cm». Zoom pela roda, arrasto com o botão do meio
    (ou o direito); clique escolhe a seção."""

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
        self.estado = "ELU"            # ELU ou ELS (painel à direita)
        self.caso = 0                  # índice do «Caso ELU»
        self.iso = False               # isostático de protensão somado ao momento
        self.hiper = False
        self.zoom = 1.0
        self.desloc = QPointF(0.0, 0.0)
        self._pan = None

    # ---- vista
    def mostrar(self, viga, res, item):
        self.viga, self.res, self.item = viga, res, item
        if self.x_secao is None and viga is not None:
            self.x_secao = 0.5 * (viga.eixos[0] + viga.eixos[-1])
        self.update()

    def enquadrar(self):
        self.zoom, self.desloc = 1.0, QPointF(0.0, 0.0)
        self.update()

    def _base(self):
        """Escala (px por cm) e origem da viga com zoom 1: a viga ocupa 30 % da largura, como no V-PRO."""
        L = self.viga.comprimento
        k = 0.30 * self.width() / L
        ox = (self.width() - L * k) / 2.0 - 0.05 * L * k
        oy = 0.12 * self.height()
        return k, ox, oy

    def _transformar(self, p: QPainter):
        k, ox, oy = self._base()
        cx, cy = self.width() / 2.0, self.height() / 2.0
        p.translate(cx + self.desloc.x(), cy + self.desloc.y())
        p.scale(self.zoom, self.zoom)
        p.translate(-cx, -cy)
        p.translate(ox, oy)
        p.scale(k, k)

    def _mundo(self, pos: QPointF) -> QPointF:
        k, ox, oy = self._base()
        cx, cy = self.width() / 2.0, self.height() / 2.0
        x = (pos.x() - cx - self.desloc.x()) / self.zoom + cx
        y = (pos.y() - cy - self.desloc.y()) / self.zoom + cy
        return QPointF((x - ox) / k, (y - oy) / k)

    def wheelEvent(self, ev):
        f = 1.2 if ev.angleDelta().y() > 0 else 1 / 1.2
        pos = ev.position()
        cx, cy = self.width() / 2.0, self.height() / 2.0
        # o ponto sob o cursor fica parado
        self.desloc = QPointF(pos.x() - cx - (pos.x() - cx - self.desloc.x()) * f,
                              pos.y() - cy - (pos.y() - cy - self.desloc.y()) * f)
        self.zoom *= f
        self.update()

    def mousePressEvent(self, ev):
        if self.viga is None:
            return
        if ev.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton):
            self._pan = ev.position()
            return
        x = min(max(self._mundo(ev.position()).x(), 0.0), self.viga.comprimento)
        self.x_secao = x
        self.secaoEscolhida.emit(x)
        self.update()

    def mouseMoveEvent(self, ev):
        if self._pan is not None:
            d = ev.position() - self._pan
            self._pan = ev.position()
            self.desloc += d
            self.update()

    def mouseReleaseEvent(self, _ev):
        self._pan = None

    # ---- desenho (unidades: cm do desenho; canetas cosméticas)
    def _caneta(self, cor, w=1.0, estilo=Qt.PenStyle.SolidLine):
        pen = QPen(cor, w, estilo)
        pen.setCosmetic(True)
        return pen

    def _fonte(self, p, alt):
        f = QFont("Consolas")
        f.setPixelSize(max(1, int(round(alt))))
        p.setFont(f)

    def _texto(self, p, x, y, txt, cor, alt, alinh="c"):
        self._fonte(p, alt)
        p.setPen(cor)
        larg = 0.62 * alt * len(txt)
        dx = {"c": -larg / 2, "e": 0.0, "d": -larg}[alinh]
        p.drawText(QPointF(x + dx, y), txt)

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), PRETO)
        v, r = self.viga, self.res
        if v is None:
            return
        self._transformar(p)
        L, h, bw = v.comprimento, v.secao.h, v.secao.bw
        th = 0.018 * L * self.esc_texto                    # altura dos textos (cm do desenho)
        y0 = 0.0
        # título
        if self.item == "Protensão - Traçado" and r is not None:
            self._desenho_tracado(p, y0, th)
            return
        self._texto(p, 0.0, y0 - 2.2 * th, v.nome, VERMELHO, 1.3 * th, "e")
        cabos = v.cabos if self.item not in ("", "Esforços") else []
        self._viga(p, v, y0, cabos, th)
        # seção à direita
        sx = L + 0.06 * L
        p.setPen(self._caneta(BRANCO))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(sx, y0, bw, h))
        self._cota_v(p, sx + bw + 0.6 * th, y0, y0 + h, _n(h, 0), th)
        self._cota_h(p, sx, sx + bw, y0 + h + 1.2 * th, _n(bw, 0), th)
        if r is None or not self.item:
            return
        D = 0.25 * L * self.esc_diagrama                    # altura de cada diagrama
        gap = 0.10 * L
        y = y0 + h + 0.35 * h + 3.5 * th + gap
        if self.item == "Protensão - Traçado":
            self._desenho_tracado(p, y, th)
            return
        for g in self._graficos():
            self._grafico(p, y, D, th, *g)
            y += D + gap

    def _viga(self, p, v, y0, cabos, th):
        """Elevação do V-PRO: contorno, pilares curtos com a quebra, P1/P2, cotas verdes (faces e vão livre),
        cabos azuis e o símbolo amarelo da seção."""
        L, h = v.comprimento, v.secao.h
        p.setPen(self._caneta(BRANCO))
        p.drawLine(QPointF(0, y0), QPointF(L, y0))
        stub = 0.35 * h
        p.drawLine(QPointF(0, y0), QPointF(0, y0 + h + stub))
        p.drawLine(QPointF(L, y0), QPointF(L, y0 + h + stub))
        livres = [0.0]
        for a, b in v.apoios:
            livres += [a, b]
        livres.append(L)
        for a, b in zip(livres[1::2], livres[2::2]):
            if b > a + 1e-6:
                p.drawLine(QPointF(a, y0 + h), QPointF(b, y0 + h))
        for i, (a, b) in enumerate(v.apoios, start=1):
            for x in (a, b):
                if 0.0 < x < L:
                    p.drawLine(QPointF(x, y0 + h), QPointF(x, y0 + h + stub))
            # quebra (zigue-zague) no pé do pilar
            yq = y0 + h + 0.6 * stub
            m = 0.5 * (a + b)
            p.drawPolyline(QPolygonF([QPointF(a - 0.15 * (b - a), yq), QPointF(m - 0.1 * (b - a), yq),
                                      QPointF(m, yq - 0.25 * stub), QPointF(m + 0.05 * (b - a), yq + 0.25 * stub),
                                      QPointF(m + 0.1 * (b - a), yq), QPointF(b + 0.15 * (b - a), yq)]))
            ultimo = i == len(v.apoios)
            self._texto(p, (a - 0.2 * (b - a)) if ultimo else (b + 0.2 * (b - a)), yq + 0.35 * th, f"P{i}",
                        BRANCO, 0.8 * th, "d" if ultimo else "e")
        # cotas
        yc = y0 + h + stub + 1.2 * th
        marcas = sorted({0.0, L} | {a for a, _b in v.apoios} | {b for _a, b in v.apoios})
        p.setPen(self._caneta(BRANCO))
        p.drawLine(QPointF(-0.01 * L, yc), QPointF(1.01 * L, yc))
        for x in marcas:
            p.drawLine(QPointF(x, yc - 0.5 * th), QPointF(x, yc + 0.5 * th))
            p.drawEllipse(QPointF(x, yc), 0.12 * th, 0.12 * th)
        for a, b in zip(marcas, marcas[1:]):
            self._texto(p, 0.5 * (a + b), yc - 0.25 * th, _n(b - a, 0), VERDE, 0.8 * th)
        for c in cabos:
            xs = np.linspace(c.x0, c.x1, 200)
            p.setPen(self._caneta(AZUL, 1.5))
            p.drawPolyline(QPolygonF([QPointF(x, y0 + h - c.z(x)) for x in xs]))
        if self.x_secao is not None:
            p.setPen(self._caneta(AMARELO, 1.2))
            p.drawLine(QPointF(self.x_secao, y0), QPointF(self.x_secao, y0 + h))
            self._simbolo(p, self.x_secao, y0 + 0.3 * h, 0.5 * th)

    def _simbolo(self, p, x, y, r):
        p.setPen(self._caneta(AMARELO))
        p.setBrush(QBrush(QColor(120, 110, 0)))
        p.drawEllipse(QPointF(x, y), r, r)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(x - r, y), QPointF(x + r, y))

    def _cota_v(self, p, x, ya, yb, txt, th):
        p.setPen(self._caneta(BRANCO))
        p.drawLine(QPointF(x, ya), QPointF(x, yb))
        for y in (ya, yb):
            p.drawLine(QPointF(x - 0.5 * th, y), QPointF(x + 0.5 * th, y))
        p.save()
        p.translate(x + 0.9 * th, 0.5 * (ya + yb))
        p.rotate(-90)
        self._texto(p, 0.0, 0.0, txt, VERDE, 0.8 * th)
        p.restore()

    def _cota_h(self, p, xa, xb, y, txt, th):
        p.setPen(self._caneta(BRANCO))
        p.drawLine(QPointF(xa - 0.5 * th, y), QPointF(xb + 0.5 * th, y))
        for x in (xa, xb):
            p.drawLine(QPointF(x, y - 0.5 * th), QPointF(x, y + 0.5 * th))
        self._texto(p, 0.5 * (xa + xb), y + 1.1 * th, txt, VERDE, 0.8 * th)

    def _graficos(self) -> list:
        """(título, [(legenda, y, cor)], invertido, limites [(valor, texto)], unidades) do item da árvore."""
        r, it = self.res, self.item
        e = r.esforcos
        z = np.zeros(len(r.x))
        if it == "Esforços":
            gf = 1.4
            if self.estado == "ELU":
                mq = e["mq_max"] + e["mq_min"]
                m = gf * (e["mg"] + mq)
                v = gf * (e["vg"] + e["vq"])
                if self.iso:
                    m = m + r.mpinf_iso
                if self.hiper:
                    m = m + np.where(r.mpinf_hip > 0, r.par.gama_p_hip_desf, r.par.gama_p_hip_fav) * r.mpinf_hip
            else:
                psi = (r.par.psi2, r.par.psi1, 1.0)[min(self.caso, 2)]
                m = e.get("mg_els", e["mg"]) + psi * (e.get("mqe_max", e["mq_max"]) + e.get("mqe_min", e["mq_min"]))
                v = e["vg"] + psi * e["vq"]
                if self.iso:
                    m = m + r.mpinf_iso
                if self.hiper:
                    m = m + r.mpinf_hip
            return [("Diagrama de momento fletor (tf.m)", [("", m / TF, CIANO)], True, []),
                    ("Diagrama de esforço cortante (tf)", [("", v / TF, AZUL)], False, []),
                    ("Diagrama de esforço normal (tf)", [("", z, QColor(230, 0, 230))], False, []),
                    ("Diagrama de momento torsor (tf.m)", [("", z, QColor(240, 140, 60))], False, [])]
        if it == "Protensão - Força":
            return [("Força de protensão (tf)", [("Po", r.p0 / TF, VERDE), ("Poo", r.pinf / TF, CIANO)], False, []),
                    ("Momento de protensão (tf.m)", [("MPo", (r.mp0_iso + r.mp0_hip) / TF, VERDE),
                                                    ("MPoo", (r.mpinf_iso + r.mpinf_hip) / TF, CIANO)], True, [])]
        if it == "Protensão - Traçado":
            return []
        if it in ("ELS-D", "ELS-F", "ELU-ATO"):
            res = "ELS-ATO" if it == "ELU-ATO" else it
            casos = r.tensoes_caso[res]
            if res == "ELS-ATO":
                nomes = [f"Etapa {k + 1}" for k in range(len(casos))]
            else:                      # a variável que traciona em cima (apoio da contínua) só quando existe
                casos = casos if float(np.min(e.get("mqe_min", e["mq_min"]))) < -1e-6 else casos[:1]
                nomes = ["Q pos.", "Q neg."]
            if len(casos) == 1:
                nomes = [""]
            li, ls, lc, _c = r.limites[res]

            def lims(t):
                return ([(t, f"σt,lim = {_n(t)} MPa")] if t is not None else []) + [(lc, f"σc,lim = {_n(lc)} MPa")]
            cores = (VERDE, CIANO, AZUL, AMARELO)
            sup, inf = ([(nome, c[f], cores[k % len(cores)]) for k, (nome, c) in enumerate(zip(nomes, casos))] for f in (0, 1))
            return [(f"Protensão: {it} Fibras superiores (MPa)", sup, False, lims(ls)),
                    (f"Protensão: {it} Fibras inferiores (MPa)", inf, False, lims(li))]
        if it == "ELS-W":
            w = vpro.els_w(r)          # 17.3.3.2 (decisão do Eng. Rodrigo, 06/12/2026)
            return [("Protensão: ELS-W (mm)", [("wk,inf", w["inf"], VERDE), ("wk,sup", w["sup"], CIANO)], False,
                     [(w["lim"], "wk,lim = 0,2 mm")])]
        if it == "Armadura passiva":
            return [("Armadura superior: As,sup (cm²)", [("As,cal", r.as_sup, AZUL), ("As,ato", r.ato["As_sup"], CIANO)],
                     False, []),
                    ("Armadura inferior: As,inf (cm²)", [("As,cal", r.as_inf, AZUL), ("As,ato", r.ato["As_inf"], CIANO)],
                     True, []),
                    ("Armadura transversal: Asw (cm²/m)", [("Asw,cal", np.maximum(r.cortante["asw"],
                                                                                  r.cortante["asw_min"]), AZUL)],
                     False, [])]
        return []

    def _grafico(self, p, y, D, th, titulo, series, invertido, limites):
        """Um diagrama do V-PRO: caixa branca da largura da viga, grade cinza nas seções, eixo em 8 valores à
        esquerda, título em cima, séries, limites em vermelho com o texto à direita, legenda à direita e a seção."""
        v, r = self.viga, self.res
        L = v.comprimento
        xs = r.x
        todos = np.concatenate([np.asarray(s, float) for _l, s, _c in series] +
                               [np.array([val for val, _t in limites] + [0.0])])
        lo, hi = float(np.min(todos)), float(np.max(todos))
        if hi - lo < 1e-9:
            lo, hi = lo - 1.0, hi + 1.0
        # eixo em valores redondos, como o V-PRO (−20, −15, … 10): passo de 1, 2, 2,5 ou 5 × 10ⁿ
        bruto = (hi - lo) / 6.0
        ordem = 10.0 ** math.floor(math.log10(bruto))
        passo = next(m * ordem for m in (1.0, 2.0, 2.5, 5.0, 10.0) if m * ordem >= bruto)
        lo, hi = math.floor(lo / passo) * passo, math.ceil(hi / passo) * passo
        n_div = max(1, int(round((hi - lo) / passo)))

        def yy(val):
            t = (val - lo) / (hi - lo)
            return y + (t if invertido else 1.0 - t) * D

        self._texto(p, 0.5 * L, y - 0.6 * th, titulo, QColor(255, 235, 200), 0.8 * th)
        p.setPen(self._caneta(QColor(110, 110, 110)))
        for xg in v.secoes:
            p.drawLine(QPointF(xg, y), QPointF(xg, y + D))
        for j in range(1, n_div):
            yg = y + D * j / n_div
            p.drawLine(QPointF(0, yg), QPointF(L, yg))
        casas = 0 if passo >= 1.0 and float(passo).is_integer() else (1 if passo * 10 >= 1 else 2)
        for j in range(n_div + 1):
            val = lo + passo * j
            self._texto(p, -0.4 * th, yy(val) + 0.25 * th, _n(val, casas), BRANCO, 0.65 * th, "d")
        if lo < 0 < hi:
            p.setPen(self._caneta(QColor(200, 200, 200), 1.5))
            p.drawLine(QPointF(0, yy(0.0)), QPointF(L, yy(0.0)))
        p.setPen(self._caneta(BRANCO))
        p.drawRect(QRectF(0, y, L, D))
        for val, txt in limites:
            p.setPen(self._caneta(VERMELHO, 1.0))
            p.drawLine(QPointF(0, yy(val)), QPointF(L, yy(val)))
            self._texto(p, L + 0.4 * th, yy(val) + 0.25 * th, txt, VERMELHO, 0.65 * th, "e")
        for k, (leg, s, cor) in enumerate(series):
            p.setPen(self._caneta(cor, 1.4))
            p.drawPolyline(QPolygonF([QPointF(x, yy(val)) for x, val in zip(xs, s)]))
            if leg:
                yl = y + 0.6 * D + 1.1 * th * k
                p.drawLine(QPointF(L + 0.4 * th, yl), QPointF(L + 1.6 * th, yl))
                self._texto(p, L + 2.0 * th, yl + 0.25 * th, leg, cor, 0.65 * th, "e")
        xsec = self.x_secao
        if xsec is not None:
            p.setPen(self._caneta(AMARELO, 1.2))
            p.drawLine(QPointF(xsec, y), QPointF(xsec, y + D))
            for k, (_leg, s, cor) in enumerate(series):         # um valor de cada lado da linha, para não se cobrirem
                val, lado = float(np.interp(xsec, xs, s)), -1 if k % 2 else 1
                self._texto(p, xsec + 0.3 * th * lado, yy(val) - 0.2 * th, _n(val, 2), cor, 0.65 * th, "d" if k % 2 else "e")
            self._simbolo(p, xsec, y + D + 0.7 * th, 0.45 * th)
            self._texto(p, xsec, y + D + 2.2 * th, f"x = {_n(xsec, 0)} cm", BRANCO, 0.65 * th)

    def _desenho_tracado(self, p, y, th):
        """Protensão – Traçado (captura 17): elevação com as seções numeradas e o z do cabo em cada uma, a planta do
        cabo, a fileira de cortes «SEÇÃO n» com o cabo e o quadro de quantitativos dos cabos à direita."""
        v = self.viga
        L, h, bw = v.comprimento, v.secao.h, v.secao.bw
        ex = max(1.0, 0.06 * L / h)                         # elevação com a altura exagerada para ler o traçado
        self._texto(p, 0.0, y - 1.6 * th, f"ELEVAÇÃO - {v.nome}", VERMELHO, 0.9 * th, "e")
        topo = y + 1.5 * th
        p.setPen(self._caneta(BRANCO))
        p.drawRect(QRectF(0, topo, L, h * ex))
        for k, xs_ in enumerate(v.secoes, start=1):
            p.setPen(self._caneta(BRANCO))
            p.drawEllipse(QPointF(xs_, topo - 0.9 * th), 0.45 * th, 0.45 * th)
            self._texto(p, xs_, topo - 0.65 * th, str(k), BRANCO, 0.55 * th)
            p.setPen(self._caneta(QColor(150, 150, 150)))
            p.drawLine(QPointF(xs_, topo), QPointF(xs_, topo + h * ex))
            for c in v.cabos[:1]:
                if c.x0 <= xs_ <= c.x1:
                    self._texto(p, xs_, topo + h * ex + 1.0 * th, _n(c.z(xs_), 1), VERDE, 0.6 * th)
        for c in v.cabos:
            xs = np.linspace(c.x0, c.x1, 200)
            p.setPen(self._caneta(AZUL, 1.5))
            p.drawPolyline(QPolygonF([QPointF(x, topo + (h - c.z(x)) * ex) for x in xs]))
            p.setBrush(QBrush(VERDE))
            for pt in c.elevacao:
                p.drawEllipse(QPointF(pt.x, topo + (h - pt.z) * ex), 0.2 * th, 0.2 * th)
            p.setBrush(Qt.BrushStyle.NoBrush)
        # planta
        yp = topo + h * ex + 4.0 * th
        self._texto(p, 0.0, yp - 0.6 * th, "PLANTA", VERMELHO, 0.8 * th, "e")
        p.setPen(self._caneta(BRANCO))
        p.drawRect(QRectF(0, yp, L, bw))
        for c in v.cabos:
            p.setPen(self._caneta(AZUL, 2.0))
            p.drawLine(QPointF(c.x0, yp + bw / 2), QPointF(c.x1, yp + bw / 2))
        # cortes
        yc = yp + bw + 8.0 * th
        n = len(v.secoes)
        e2 = 2.0                                     # cortes em escala dupla da elevação, como o V-PRO
        passo = max((L + 0.4 * L) / n, 3.0 * bw * e2)
        p.setPen(self._caneta(QColor(150, 150, 150)))
        for xs_ in v.secoes:                         # linhas de chamada das seções abaixo da planta
            p.drawLine(QPointF(xs_, yp + bw + 1.0 * th), QPointF(xs_, yp + bw + 4.0 * th))
        for k, xs_ in enumerate(v.secoes, start=1):
            x0 = -0.05 * L + (k - 1) * passo
            self._texto(p, x0, yc - 0.8 * th, f"SEÇÃO {k}", VERMELHO, 0.6 * th, "e")
            p.setPen(self._caneta(BRANCO))
            p.drawRect(QRectF(x0, yc, bw * e2, h * e2))
            for c in v.cabos:
                if c.x0 <= xs_ <= c.x1:
                    p.setBrush(QBrush(AZUL))
                    p.setPen(self._caneta(AZUL))
                    yy = yc + (h - c.z(xs_)) * e2
                    p.drawEllipse(QPointF(x0 + bw * e2 / 2, yy), 0.08 * bw * e2, 0.08 * bw * e2)
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    self._texto(p, x0 + bw * e2 + 0.3 * th, yy + 0.25 * th, _n(c.z(xs_), 1), VERDE, 0.5 * th, "e")
            self._texto(p, x0 + bw * e2 / 2, yc + h * e2 + 1.0 * th, _n(bw, 0), VERDE, 0.5 * th)
        # quadro de quantitativos
        self._quadro_quantitativos(p, L + 0.08 * L, topo - 1.5 * th, th)

    def _quadro_quantitativos(self, p, x, y, th):
        v = self.viga
        cab = ["CABO", "Nº CORD.", "CORDOALHA", "COMPR. (m)", "PESO (kg)", "ATIVAS", "PASSIVAS"]
        larg = [3.5, 4.0, 7.0, 5.0, 5.0, 4.0, 4.5]
        linhas = []
        peso_tot = 0.0
        for c in v.cabos:
            comp = sum(math.hypot(b.x - a.x, (b.z - a.z)) for a, b in zip(c.elevacao, c.elevacao[1:])) / 100.0
            kgm = 0.79 if "12,7" in c.cordoalha else 1.10
            peso = c.n * comp * kgm
            peso_tot += peso
            ativas = c.n * (2 if c.protensao == "Bilateral" else 1)
            linhas.append([c.nome, str(c.n), c.cordoalha, _n(comp, 2), _n(peso, 1), str(ativas),
                           str(c.n * 2 - ativas)])
        alt = 1.3 * th
        xs = [x]
        for w in larg:
            xs.append(xs[-1] + w * th)
        p.setPen(self._caneta(BRANCO))
        total = len(linhas) + 2
        p.drawRect(QRectF(x, y, xs[-1] - x, alt * total))
        self._texto(p, 0.5 * (x + xs[-1]), y + 0.9 * th, "QUANTITATIVO DE CABOS E ANCORAGENS", BRANCO, 0.6 * th)
        for i, linha in enumerate([cab] + linhas, start=1):
            yl = y + alt * i
            p.setPen(self._caneta(BRANCO))
            p.drawLine(QPointF(x, yl), QPointF(xs[-1], yl))
            for j, t in enumerate(linha):
                self._texto(p, 0.5 * (xs[j] + xs[j + 1]), yl + 0.9 * th, t, BRANCO, 0.5 * th)
        for xx in xs[1:-1]:
            p.drawLine(QPointF(xx, y + alt), QPointF(xx, y + alt * total))
        self._texto(p, x, y + alt * total + 1.0 * th, f"Peso total das cordoalhas: {_n(peso_tot, 1)} kg", BRANCO,
                    0.55 * th, "e")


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
        """Elevação em verdadeira grandeza, da largura do quadro (como o V-PRO, captura 03)."""
        v = self.viga
        w = self.width() - 30
        alt = w / v.comprimento * v.secao.h
        return _Tela(QRectF(15, max(10.0, 0.25 * self.height() - alt / 2), w, alt), v.comprimento, v.secao.h, 1.0)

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
        # como o V-PRO: y e dy na elevação (altura do cabo e inclinação), z e dz na planta
        p.drawText(QPointF(tx, 80), f"Coordenadas cabo {self.cabo.nome}:")
        p.drawText(QPointF(tx, 104), f"y = {_n(z, 1)} cm")
        p.drawText(QPointF(tx, 128), f"dy = {_n(math.degrees(math.atan(dz)), 1)}°")
        p.drawText(QPointF(tx, 176), "z = 0,0 cm")
        p.drawText(QPointF(tx, 200), "dz = 0,0°")
        # cota da altura do cabo à esquerda da seção
        xc = sx - 30
        p.setPen(QPen(BRANCO, 1))
        p.drawLine(QPointF(xc, q.y()), QPointF(xc, sy + v.secao.h * k))
        p.drawLine(QPointF(xc - 5, q.y()), QPointF(q.x(), q.y()))
        p.drawLine(QPointF(xc - 5, sy + v.secao.h * k), QPointF(sx, sy + v.secao.h * k))
        p.setPen(VERDE)
        p.setFont(QFont("Consolas", 10))
        p.drawText(QPointF(xc - 26, 0.5 * (q.y() + sy + v.secao.h * k) + 4), _n(z, 0))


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
        bts_fim = QHBoxLayout()                      # «Cancelar» e «Ok», nessa ordem, como o V-PRO
        bts_fim.addStretch(1)
        b_cancelar, b_ok = QPushButton("Cancelar"), QPushButton("Ok")
        b_cancelar.clicked.connect(self.reject)
        b_ok.clicked.connect(self.accept)
        b_ok.setDefault(True)
        bts_fim.addWidget(b_cancelar)
        bts_fim.addWidget(b_ok)
        lay.addLayout(bts_fim)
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

    def _tabela_editada(self, it):
        """Só o valor editado muda (os outros ficam sem o arredondamento da tabela); o que não serve volta ao do cabo."""
        i, j, c = it.row(), it.column(), self._cabo
        campo = {1: "x", 2: "z", 3: "theta"}[j]
        try:
            pts = list(c.elevacao)
            pts[i] = replace(pts[i], **{campo: float(it.text().replace(",", "."))})
            novo = vpro.Cabo(c.nome, c.n, c.cordoalha, c.protensao, c.placas, pts)
            novo.validar(self.viga.secao.h)
        except (ValueError, vpro.ErroVPro):
            self.tab_elev.blockSignals(True)
            it.setText(_n(getattr(c.elevacao[i], campo), 2 if campo == "theta" else 1))
            self.tab_elev.blockSignals(False)
            return
        self.cabos[self.elev.atual] = novo
        self.secao.mostrar(novo, self.elev.x_secao)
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

    def accept(self):
        """O cálculo entende a 1ª etapa sem cabo como «todos», e põe nela o cabo sem etapa: nenhum dos dois passa como está na tabela."""
        linhas = range(self.tab.rowCount())
        marcados = [{k for k in range(len(self.viga.cabos)) if self.tab.item(i, 3 + k).checkState() == Qt.CheckState.Checked}
                    for i in linhas]
        soltos = [c.nome for k, c in enumerate(self.viga.cabos) if not any(k in m for m in marcados)]
        if self.viga.cabos and (soltos or not marcados[0]):
            QMessageBox.warning(self, "Etapas", f"Marque a etapa em que se protende: {', '.join(soltos)}." if soltos else
                                "A 1ª etapa precisa de pelo menos um cabo.")
            return
        super().accept()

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
        g3 = QGroupBox("Armadura passiva")
        from PySide6.QtWidgets import QRadioButton
        l3 = QVBoxLayout(g3)
        r1, r2 = QRadioButton("Detalhamento"), QRadioButton("Dimensionamento")
        r1.setChecked(True)
        l3.addWidget(r1)
        l3.addWidget(r2)
        g3.setEnabled(False)            # como no V-PRO: só com a passiva detalhada
        topo = QHBoxLayout()
        topo.addWidget(g1)
        topo.addWidget(g2, 1)
        topo.addWidget(g3)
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

    def __init__(self, titulo: str, abas: list[tuple[str, list[str], list[list[str]]]], pai=None, viga: str = "V1"):
        super().__init__(pai)
        self.setWindowTitle(titulo)
        lay = QVBoxLayout(self)
        topo = QHBoxLayout()
        self.viga = QComboBox()
        self.viga.addItem(viga)
        topo.addWidget(QLabel("Viga:"))
        topo.addWidget(self.viga)
        topo.addStretch(1)
        lay.addLayout(topo)
        self.tabelas = []
        if len(abas) > 1:
            t = QTabWidget()
            lay.addWidget(t)
        for nome, cab, linhas in abas:
            tab = QTableWidget(len(linhas), len(cab))
            tab.setObjectName(f"tabela_{nome}")
            tab.setHorizontalHeaderLabels([c.replace(" (", "\n(") for c in cab])
            tab.verticalHeader().setVisible(False)
            tab.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            for i, linha in enumerate(linhas):
                for j, val in enumerate(linha):
                    it = QTableWidgetItem(val)
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    tab.setItem(i, j, it)
            tab.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            tab.verticalHeader().setDefaultSectionSize(18)
            tab.horizontalHeader().setMinimumHeight(34)
            f = tab.font()
            f.setPointSizeF(8.0)
            tab.setFont(f)
            self.tabelas.append(tab)
            if len(abas) > 1:
                t.addTab(tab, nome)
            else:
                lay.addWidget(tab)
        ok = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        ok.accepted.connect(self.accept)
        lay.addWidget(ok)
        self.resize(1000, 380)


def tabelas_flexao(r: vpro.ResultadoVPro) -> list:
    sec = r.viga.secao
    d = sec.h - r.par.dl
    bf, hf = (sec.bf, sec.hf) if sec.hf > 0 else (0.0, 0.0)          # retangular: 0,0 como o V-PRO
    cab = ["x (cm)", "bw (cm)", "d (cm)", "bf (cm)", "hf (cm)", "Msd (tf.m)", "As (cm²)", "As' (cm²)", "xLN (cm)",
           "Mrd (tf.m)"]
    inf, sup, ato = [], [], []
    for s in r.secoes:
        base = [_n(s["x"], 1), _n(sec.bw, 1), _n(d, 1), _n(bf, 1), _n(hf, 1)]
        inf.append(base + [_n(s["Msd_inf"] / TF), _n(s["As_inf"], 3), "0,000", _n(s["xLN_inf"], 1),
                           _n(s["MRd_inf"] / TF)])
        sup.append(base + [_n(s["Msd_sup"] / TF), _n(s["As_sup"], 3), "0,000", _n(s["xLN_sup"], 1),
                           _n(s["MRd_sup"] / TF)])
        a = s["ATO"]
        ato.append([_n(s["x"], 1), _n(a["gP0"] / TF), _n(a["gMp0"] / TF), "0,00", _n(a["Ms"] / TF), _n(a["sigma_i"]),
                    _n(a["sigma_s"]), _n(a["Rtd"] / TF), _n(a["As_inf"], 3), _n(a["As_sup"], 3)])
    cab_ato = ["x (cm)", "γp·P0 (tf)", "γp·Mp0 (tf.m)", "Ns (tf)", "Ms (tf.m)", "σc,i (MPa)", "σc,s (MPa)",
               "Rtd (tf)", "As,inf (cm²)", "As,sup (cm²)"]
    return [("Armadura inferior (As,inf)", cab, inf), ("Armadura superior (As,sup)", cab, sup),
            ("Armadura ELU-ATO", cab_ato, ato)]


def tabela_cisalhamento(r: vpro.ResultadoVPro) -> list:
    sec = r.viga.secao
    d = sec.h - r.par.dl
    cab = ["x (cm)", "bw (cm)", "d (cm)", "Vsd (tf)", "Vpd (tf)", "Vrd2 (tf)", "M0 (tf.m)", "Msd,max (tf.m)",
           "Vc0 (tf)", "Vc (tf)", "Asw/s (cm²/m)"]
    linhas = []
    for s in r.secoes:
        c = s["CORT"]
        linhas.append([_n(s["x"], 1), _n(sec.bw, 1), _n(d, 1), _n(c["vsd_ext"] / TF), _n(c["vpd"] / TF),
                       _n(c["vrd2"] / TF), _n(c["m0"] / TF), _n(c["msd_max"] / TF), _n(c["vc0"] / TF),
                       _n(c["vc"] / TF), _n(c["asw"], 3)])
    return [("Cisalhamento", cab, linhas)]


def tabela_protensao(r: vpro.ResultadoVPro) -> list:
    cab = ["x (cm)", "ep (cm)", "Po (tf)", "Poo (tf)", "MPo (tf.m)", "MPoo (tf.m)"]
    linhas = [[_n(s["x"], 1), _n(s["ep"], 1), _n(s["P0"] / TF), _n(s["Pinf"] / TF), _n(s["MP0"] / TF),
               _n(s["MPinf"] / TF)] for s in r.secoes]
    return [("Protensão", cab, linhas)]


# ---------------------------------------------------------------------------------------------- janela principal
class JanelaCalculadoraVPro(QMainWindow):
    """A janela principal (captura 01). `passiva`: {"entrada", "esforco", "par"} da viga do modelo para o botão
    «Detalhar armadura passiva» (VP.5); sem ele (avulsa), os sintetizados pelo motor."""

    def __init__(self, viga: vpro.VigaVPro, pai=None, passiva: dict | None = None):
        super().__init__(pai)
        self.viga = viga
        self.passiva = passiva or {}
        self.detalhe = None
        self.detalhe_cabos = None
        self.ajustes_cabos: dict = {}      # nome do cabo → ajustes do detalhe (aba «Protensão» do editor, VP.8)
        # edições da passiva pelo editor comum das vigas (VP.8): os campos da `Viga` do modelo
        self.edicoes_passiva: dict = {"tipo_estribo": "Automático", "bitolas_impostas": {}, "edicoes_armadura": [],
                                      "cortes_extras": []}
        self.fretagem = True               # «Calcular e detalhar a fretagem» (Eng. Rodrigo, 06/12/2026)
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
        # «Caso ELU» na barra e, à direita, ELU/ELS e o iso/hiperestático de protensão (captura 02)
        self.caso_elu = QComboBox()
        self.caso_elu.setObjectName("caso_elu")
        self.caso_elu.setMinimumWidth(260)
        self.tb.addSeparator()
        self.tb.addWidget(QLabel(" Caso ELU: "))
        self.tb.addWidget(self.caso_elu)
        from PySide6.QtWidgets import QCheckBox, QRadioButton
        self.r_elu = QRadioButton("Estado Limite Último (ELU)")
        self.r_els = QRadioButton("Estado Limite Serviço (ELS)")
        self.r_elu.setChecked(True)
        self.c_iso = QCheckBox("Isostático de protensão")
        self.c_hiper = QCheckBox("Hiperestático de protensão")
        painel = QWidget()
        painel.setObjectName("painel_estado")
        painel.setFixedWidth(215)
        lp = QVBoxLayout(painel)
        for w in (self.r_elu, self.r_els):
            lp.addWidget(w)
        lp.addSpacing(8)
        for w in (self.c_iso, self.c_hiper):
            lp.addWidget(w)
        lp.addStretch(1)
        self.painel = painel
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
        ld.setSpacing(0)
        # P.12f2: o botão «3D» da barra troca a área gráfica pelo esquema em 3D cotado da viga
        self.esquema = Esquema3D(lambda: viga_vpro(self.viga))
        self.area.espelho = self.esquema
        self.pilha = QStackedWidget()
        self.pilha.addWidget(self.area)
        self.pilha.addWidget(self.esquema)
        self.a_3d.toggled.connect(lambda ligado: self.pilha.setCurrentIndex(int(ligado)))
        ld.addWidget(self.pilha, 1)
        corpo = QSplitter()
        corpo.addWidget(self.arvore)
        corpo.addWidget(direita)
        corpo.addWidget(painel)
        corpo.setSizes([180, 2000, 215])
        corpo.setChildrenCollapsible(False)
        corpo.setStretchFactor(1, 1)
        central = QWidget()
        lc = QVBoxLayout(central)
        lc.setContentsMargins(4, 2, 4, 2)
        lc.addWidget(corpo, 1)
        lc.addLayout(base)
        self.setCentralWidget(central)
        self.arvore.currentItemChanged.connect(self._item)
        self.caso_elu.currentIndexChanged.connect(self._caso)
        self.r_elu.toggled.connect(self._estado_limite)
        self.c_iso.toggled.connect(self._caso)
        self.c_hiper.toggled.connect(self._caso)
        self._estado_limite()
        self.sl_diag.valueChanged.connect(self._escalas)
        self.sl_texto.valueChanged.connect(self._escalas)
        self.recalcular()
        self._item(None)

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
        # VP.8 (06/12/2026): passiva e cabos num detalhe só, no editor de armaduras com a aba «Protensão»
        self.a_detalhar = QAction("Detalhar viga (passiva e cabos)", self)
        self.a_detalhar.setObjectName("detalhar_passiva")
        self.a_detalhar.setToolTip("Gera o detalhamento da armadura passiva no padrão das vigas do Estructo, com o As "
                                   "desta calculadora, e abaixo a elevação e os cortes dos cabos no padrão do "
                                   "FNSvigas, com as ferramentas de edição do traçado (aba «Protensão»)")
        resm.addSeparator()
        resm.addAction(self.a_detalhar)
        ajuda = mb.addMenu("Ajuda")
        a_sobre = QAction("Sobre a calculadora de viga protendida", self)
        a_sobre.triggered.connect(lambda: QMessageBox.information(
            self, "Viga protendida", "Calculadora de viga protendida com monocordoalhas engraxadas (NBR 6118), com o "
            "funcionamento do V-PRO. Unidades: cm, tf (1 tf = 10 kN), tf.m e MPa."))
        ajuda.addAction(a_sobre)
        # barra na ordem do V-PRO: protensão (cabos), tensão, As, Asw, P | enquadrar, zoom + e −
        tb = self.tb = QToolBar("Viga protendida")
        tb.setObjectName("barra_vpro")
        tb.setMovable(False)
        self.a_enquadrar = QAction("Enquadrar", self)
        self.a_mais = QAction("Zoom +", self)
        self.a_menos = QAction("Zoom −", self)
        for a, t in ((self.a_cabos, "Cabos"), (self.a_tensao, "σ"), (self.a_flexao, "As"), (self.a_cis, "Asw"),
                     (self.a_prot, "P"), (None, None), (self.a_enquadrar, "⤢"), (self.a_mais, "+"), (self.a_menos, "−"),
                     (None, None), (self.a_detalhar, "Detalhar viga")):
            if a is None:
                tb.addSeparator()
                continue
            b = QAction(t, self)
            b.setToolTip(a.text())
            b.triggered.connect(a.trigger)
            tb.addAction(b)
        self.a_3d = QAction("3D", self)
        self.a_3d.setObjectName("esquema_3d")
        self.a_3d.setCheckable(True)
        self.a_3d.setToolTip("Esquema em 3D da viga com as dimensões, os apoios e os cabos")
        tb.addAction(self.a_3d)
        # P.12d6b (Eng. Rodrigo, 07/12/2026: «para todas, adicione um botão para exportar o detalhe em dxf», «detalhe
        # de armaduras e memorial de cálculo»): os mesmos botões das outras calculadoras, na barra, e no menu Arquivo
        from estructo_ui.exportar_calculadora import Exportador
        self.exportador = Exportador(self, "Viga protendida", em_dia=lambda: self.res is not None,
                                     memorial=self.memorial_widgets, documentos=self.documentos_do_detalhe,
                                     nome=lambda: self.viga.nome, situacao=self.situacao)
        tb.addSeparator()
        for b in (self.exportador.botao_dxf, self.exportador.botao_pdf):
            b.setMinimumHeight(28)
            tb.addWidget(b)
        self.a_exportar_dxf = QAction("Exportar detalhe DXF…", self)
        self.a_exportar_pdf = QAction("Exportar memorial PDF…", self)
        self.a_exportar_dxf.triggered.connect(lambda: self.exportador.exportar_dxf())
        self.a_exportar_pdf.triggered.connect(lambda: self.exportador.exportar_pdf())
        arq.insertAction(self.a_fechar, self.a_exportar_dxf)
        arq.insertAction(self.a_fechar, self.a_exportar_pdf)
        arq.insertSeparator(self.a_fechar)
        self.addToolBar(tb)
        self.a_enquadrar.triggered.connect(lambda: self.area.enquadrar())
        self.a_mais.triggered.connect(lambda: self._zoom(1.25))
        self.a_menos.triggered.connect(lambda: self._zoom(0.8))
        self.a_cabos.triggered.connect(self.editar_cabos)
        self.a_etapas.triggered.connect(self.editar_etapas)
        self.a_secoes.triggered.connect(self.editar_secoes)
        self.a_criterios.triggered.connect(self.editar_criterios)
        self.a_tensao.triggered.connect(lambda: DialogoTensao(self.res, self).exec() if self.res else None)
        self.a_flexao.triggered.connect(lambda: self._tabela("Resultados - Flexão", tabelas_flexao))
        self.a_cis.triggered.connect(lambda: self._tabela("Resultados - Cisalhamento", tabela_cisalhamento))
        self.a_prot.triggered.connect(lambda: self._tabela("Força de protensão", tabela_protensao))
        self.a_detalhar.triggered.connect(self.detalhar_passiva)

    # ---- exportação (P.12d6b)
    def documentos_do_detalhe(self) -> list:
        """A passiva e os cabos num detalhe só (`vpro.documento_viga`, o do «Detalhar viga»); com o detalhe aberto, o
        que está nele (com as edições feitas no editor)."""
        if self.res is None:
            return []
        if self.detalhe is not None and self.detalhe.isVisible():
            return [self.detalhe.vista.doc]
        ativo = self.viga.cabos[0].nome if self.viga.cabos else ""
        return [vpro.documento_viga(self.res, self.passiva, self.ajustes_cabos, ativo, self.viga.nome,
                                    edicoes=self.edicoes_passiva, fretagem=self.fretagem)]

    def situacao(self) -> str:
        if self.res is None:
            return self.erro or ""
        return "; ".join(f"{k}: {'atende' if ok else 'NÃO ATENDE'}" for k, ok in self.res.verificacoes())

    def memorial_widgets(self):
        """(entrada, resultados) para o memorial: a viga, a seção e os cabos; as tabelas de Flexão, Cisalhamento e
        Protensão (as mesmas dos diálogos de Resultados, colunas do V-PRO)."""
        from PySide6.QtWidgets import QLineEdit, QTableWidget, QTableWidgetItem, QWidget

        def campo(t):                                           # campo só de leitura: o memorial lê rótulo + valor
            c = QLineEdit(t)
            c.setReadOnly(True)
            return c
        v, r = self.viga, self.res
        entrada = QWidget(self)
        f = QFormLayout(entrada)
        sec = v.secao
        f.addRow("Viga", campo(v.nome))
        f.addRow("Comprimento (cm)", campo(_n(v.comprimento, 1)))
        f.addRow("Seção bw × h (cm)", campo(f"{_n(sec.bw, 1)} × {_n(sec.h, 1)}"))
        if sec.hf > 0:
            f.addRow("Mesa bf × hf (cm)", campo(f"{_n(sec.bf, 1)} × {_n(sec.hf, 1)}"))
        f.addRow("fck (MPa)", campo(_n(v.fck, 0)))
        for c in v.cabos:
            f.addRow(f"Cabo {c.nome}", campo(f"{c.n} cordoalhas {c.cordoalha}, protensão {c.protensao.lower()}"))
        resultados = QWidget(self)
        lay = QVBoxLayout(resultados)
        for titulo, fn in (("Flexão", tabelas_flexao), ("Cisalhamento", tabela_cisalhamento),
                           ("Protensão", tabela_protensao)):
            for nome, cab, linhas in fn(r):
                lay.addWidget(QLabel(f"<b>{titulo} — {nome}</b>" if nome != titulo else f"<b>{titulo}</b>"))
                t = QTableWidget(len(linhas), len(cab))
                t.setHorizontalHeaderLabels(cab)
                t.verticalHeader().setVisible(False)
                for i, ln in enumerate(linhas):
                    for j, val in enumerate(ln):
                        t.setItem(i, j, QTableWidgetItem(str(val)))
                lay.addWidget(t)
        for w in (entrada, resultados):
            w.hide()
        return entrada, resultados

    def _tabela(self, titulo, f):
        if self.res is not None:
            DialogoTabela(titulo, f(self.res), self, self.viga.nome).exec()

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
        mapa = {"ELS-D": "ELS-D", "ELS-F": "ELS-F", "ELS-W": "ELS-W", "ELU-ATO": "ELS-ATO"}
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
        # como o V-PRO: o «Caso ELU» e o painel ELU/ELS e iso/hiper só valem nos Esforços
        self.painel.setVisible(nome == "Esforços")
        self.caso_elu.setEnabled(nome == "Esforços")
        self.area.mostrar(self.viga, self.res, nome)

    def _zoom(self, f):
        self.area.zoom *= f
        self.area.update()

    def _estado_limite(self, *_):
        elu = self.r_elu.isChecked()
        self.caso_elu.blockSignals(True)
        self.caso_elu.clear()
        if elu:
            self.caso_elu.addItems(["1 - Todas permanentes e acidentais (1,4·G + 1,4·Q)"])
        else:
            self.caso_elu.addItems(["1 - CQPERM: G + ψ2·Q", "2 - CFREQ: G + ψ1·Q", "3 - CRARA: G + Q"])
        self.caso_elu.blockSignals(False)
        self._caso()

    def _caso(self, *_):
        self.area.estado = "ELU" if self.r_elu.isChecked() else "ELS"
        self.area.caso = max(self.caso_elu.currentIndex(), 0)
        self.area.iso = self.c_iso.isChecked()
        self.area.hiper = self.c_hiper.isChecked()
        self.area.update()

    def _escalas(self, *_):
        self.area.esc_diagrama = self.sl_diag.value() / 100.0
        self.area.esc_texto = self.sl_texto.value() / 100.0
        self.area.update()

    # ---- edição
    def editar_cabos(self):
        d = DialogoCabos(self.viga, self.r_min, self.cobrimento, self)
        if d.exec():
            nomes = {c.nome for c in d.cabos}
            self.ajustes_cabos = {n: a for n, a in self.ajustes_cabos.items() if n in nomes}
            self.aplicar_cabos(d.cabos)
            self._refazer_detalhe()

    def aplicar_cabos(self, cabos):
        self.viga.cabos = [vpro.copiar_cabo(c, c.nome) for c in cabos]
        nomes = [c.nome for c in cabos]
        etapas = [vpro.Etapa(e.pp, e.fck, tuple(n for n in e.cabos if n in nomes)) for e in self.viga.etapas]
        if etapas and etapas[0].cabos:            # o cabo novo entra na 1ª etapa, como no cálculo
            sem = tuple(n for n in nomes if not any(n in e.cabos for e in etapas))
            etapas[0] = vpro.Etapa(etapas[0].pp, etapas[0].fck, etapas[0].cabos + sem)
        self.viga.etapas = etapas
        self.recalcular()

    def _refazer_detalhe(self):
        """O detalhe aberto acompanha o que mudou aqui."""
        if self.detalhe is not None and self.detalhe.isVisible():
            self.detalhe.calculadora_mudou()

    def editar_etapas(self):
        d = DialogoEtapas(self.viga, self)
        if d.exec():
            try:
                self.viga.etapas = d.etapas()
            except (ValueError, AttributeError):
                QMessageBox.warning(self, "Etapas", "Valores inválidos na tabela de etapas.")
                return
            self.recalcular()
            self._refazer_detalhe()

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
        """VP.5 + VP.8: a passiva e, abaixo, os cabos num detalhe só, no editor de armaduras com a aba «Protensão»
        (pedido do Eng. Rodrigo, 06/12/2026: a passiva junto com a elevação dos cabos e os botões de edição do
        traçado como no FNSvigas)."""
        if self.res is None:
            QMessageBox.warning(self, "Detalhamento", self.erro or "Sem resultado.")
            return None
        from estructo_ui.janelas.editor_vpro import JanelaEditorVPro
        try:
            self.detalhe = JanelaEditorVPro(self, self)
        except (ValueError, vpro.ErroVPro) as erro:
            QMessageBox.warning(self, "Detalhamento", str(erro))
            return None
        self.detalhe_cabos = self.detalhe
        self.detalhe.show()
        return self.detalhe

    def detalhar_cabos(self):
        """VP.6: a elevação e os cortes dos cabos no padrão do FNSvigas, no mesmo detalhe da passiva (VP.8)."""
        return self.detalhar_passiva()
