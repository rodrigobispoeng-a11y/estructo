"""Abas do visualizador do pilar com a «Análise de uma seção» (pedido do Eng. Rodrigo, 22/11/2026, tela do TQS):
o diagrama N, M, 1/r com a rigidez secante e a tensão nas armaduras em serviço. Sem cálculo próprio: o domínio é
`estructo.pilares.analise_secao`. As contas só rodam quando a aba é aberta ou o botão é apertado."""
from __future__ import annotations

import math

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

from estructo.pilares import analise_secao as an
from estructo_ui.tema import CORES

COR_085, COR_110, COR_SECANTE = "#1BA1C9", "#3F6FD8", CORES.texto_secundario


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _grafico(titulo: str, x: str, y: str, aspecto: bool = False) -> pg.PlotWidget:
    g = pg.PlotWidget()
    g.setTitle(titulo, color=CORES.texto, size="11pt")
    g.setLabel("bottom", x)
    g.setLabel("left", y)
    g.showGrid(x=True, y=True, alpha=0.18)
    g.setAspectLocked(aspecto)
    g.setMenuEnabled(False)
    g.getPlotItem().hideButtons()
    return g


class DiagramaNM1rAba(QWidget):
    """As curvas com 0,85·fcd e 1,10·fcd, a secante até o ponto B e os valores de MRd, MRd/γf3, (EI)sec e κ."""

    def __init__(self, secao, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("abaDiagramaNM1r")
        self.secao = secao
        self.direcao = QComboBox()
        self.direcao.setObjectName("direcaoNM1r")
        self.direcao.addItem("Mx", math.pi / 2)
        self.direcao.addItem("My", 0.0)
        self.direcao.currentIndexChanged.connect(lambda _k: self.calcular())
        self.valores = QLabel()
        self.valores.setWordWrap(True)
        self.valores.setObjectName("textoSecundario")
        self.grafico = _grafico("Diagrama N, M, 1/r", "1/r (1/m)", "M (tf·m)")
        topo = QHBoxLayout()
        topo.addWidget(QLabel("Diagrama"))
        topo.addWidget(self.direcao)
        topo.addWidget(self.valores, 1)
        col = QVBoxLayout(self)
        col.setContentsMargins(4, 4, 4, 4)
        col.addLayout(topo)
        col.addWidget(self.grafico, 1)
        self.n = None
        self.f, self.un_f, self.un_m = 1.0, "kN", "kN·m"
        self.resultado = None

    def definir(self, n: float, f: float, un_f: str, un_m: str) -> None:
        """N do caso (kN) e a unidade da tela; o cálculo fica para quando a aba aparece."""
        mudou = (n, f) != (self.n, self.f)
        self.n, self.f, self.un_f, self.un_m = n, f, un_f, un_m
        if mudou:
            self.resultado = None
            if self.isVisible():
                self.calcular()

    def showEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().showEvent(evento)
        if self.resultado is None and self.n is not None:
            self.calcular()

    def calcular(self) -> None:
        if self.n is None:
            return
        beta = float(self.direcao.currentData())
        f = self.f
        d = an.diagrama_n_m_curvatura(self.secao, self.n, beta)
        neg = an.diagrama_n_m_curvatura(self.secao, self.n, beta + math.pi)
        self.resultado = (d, neg)
        g = self.grafico
        g.clear()
        nome = self.direcao.currentText()
        g.setTitle(f"Diagrama N, {nome}, 1/r em N = {_br(self.n * f, 1)} {self.un_f}", color=CORES.texto)
        g.setLabel("left", f"{nome}d ({self.un_m})")
        g.addLine(x=0, pen=pg.mkPen(CORES.borda_forte))
        g.addLine(y=0, pen=pg.mkPen(CORES.borda_forte))
        for curva, curva_neg, cor, rot in ((d.curva_085, neg.curva_085, COR_085, "0,85·fcd"),
                                           (d.curva_110, neg.curva_110, COR_110, "1,10·fcd")):
            k = [-c for c, _m in reversed(curva_neg)] + [c for c, _m in curva]
            m = [-mm * f for _c, mm in reversed(curva_neg)] + [mm * f for _c, mm in curva]
            g.plot(np.array(k), np.array(m), pen=pg.mkPen(cor, width=2))
            if curva:
                t = pg.TextItem(rot, color=cor, anchor=(1, 1.1) if cor == COR_085 else (1, -0.1))
                t.setPos(curva[-1][0], curva[-1][1] * f)
                g.addItem(t)
        for r, s in ((d, 1), (neg, -1)):
            if math.isfinite(r.curvatura_b):
                kb, mb = s * r.curvatura_b, s * r.m_b * f
                g.plot([0.0, kb], [0.0, mb], pen=pg.mkPen(COR_SECANTE, width=1))
                g.plot([kb, kb, 0.0], [0.0, mb, mb], pen=pg.mkPen(COR_SECANTE, width=1, style=Qt.PenStyle.DashLine))
                g.plot([0.0], [s * r.m_rd * f], symbol="o", symbolSize=5, pen=None, symbolBrush=COR_085)
                for texto, x, y, ancora in ((f"MRd = {_br(s * r.m_rd * f)}", 0.0, s * r.m_rd * f,
                                             (1.05, 1.0) if s > 0 else (1.05, 0.0)),
                                            (_br(mb), 0.0, mb, (1.05, 0.0) if s > 0 else (1.05, 1.0)),
                                            (f"{kb:.6f}".replace(".", ","), kb, 0.0, (0.5, -0.2) if s > 0 else (0.5, 1.2))):
                    t = pg.TextItem(texto, color=CORES.texto_secundario, anchor=ancora)
                    t.setPos(x, y)
                    g.addItem(t)
        if math.isfinite(d.curvatura_b):
            self.valores.setText(f"MRd = {_br(d.m_rd * f)} {self.un_m} · MRd/γf3 = {_br(d.m_b * f)} {self.un_m} · "
                                 f"(1/r)B = {_br(d.curvatura_b, 6)} 1/m · (EI)sec = {_br(d.ei_sec * f, 1)} {self.un_f}·m² · "
                                 f"κ = {_br(d.kappa, 1)} (15.3.1; 1,10·fcd pela D-223)")
        else:
            self.valores.setText(f"MRd = {_br(d.m_rd * f)} {self.un_m}; a curva com 1,10·fcd não alcança MRd/γf3")


class TensaoServicoAba(QWidget):
    """N, Mx e My de serviço e o Ecs; as tensões nas barras (MPa, tração +) escritas junto de cada barra."""

    def __init__(self, secao, parent=None, mapa_cores: int = 0) -> None:
        super().__init__(parent)
        self.setObjectName("abaTensaoServico")
        self.secao = secao
        self.f, self.un_f, self.un_m = 1.0, "kN", "kN·m"

        def campo(nome, casas=2, faixa=(-1e5, 1e5)):
            c = QDoubleSpinBox()
            c.setObjectName(nome)
            c.setDecimals(casas)
            c.setRange(*faixa)
            c.setKeyboardTracking(False)
            return c
        self.n, self.mx, self.my = campo("nServico"), campo("mxServico"), campo("myServico")
        self.ecs = campo("ecsServico", 0, (1000.0, 60000.0))
        self.ecs.setValue(round(an.modulo_padrao(secao.concreto.fck)))
        self.ecs.setSuffix(" MPa")
        self.calcular_botao = QPushButton("Calcular")
        self.calcular_botao.clicked.connect(self.calcular)
        self.form = QFormLayout()
        self.rotulos = [QLabel() for _ in range(3)]
        for r, c in zip(self.rotulos, (self.n, self.mx, self.my)):
            self.form.addRow(r, c)
        self.form.addRow("Ecs (8.2.8)", self.ecs)
        self.form.addRow(self.calcular_botao)
        nota = QLabel("Esforços em serviço; tensões em MPa, tração (+) e compressão (−); estádio II (17.3.3.2).")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        self.form.addRow(nota)
        esquerda = QWidget()
        caixa = QVBoxLayout(esquerda)
        caixa.setContentsMargins(0, 0, 0, 0)
        caixa.addLayout(self.form)
        caixa.addStretch(1)
        esquerda.setFixedWidth(260)
        # a mesma representação da «Seção no ELU» (escala de cores, linha neutra, barras em escala; pedido do Eng.
        # Rodrigo, 22/11/2026), com o valor da tensão escrito junto de cada barra
        from estructo_ui.pilares.secao_tensoes import SecaoTensoes
        self.vista = SecaoTensoes(mapa_cores=mapa_cores)
        self.grafico = self.vista.grafico
        linha = QHBoxLayout(self)
        linha.setContentsMargins(4, 4, 4, 4)
        linha.addWidget(esquerda)
        linha.addWidget(self.vista, 1)
        self.tensoes = []
        self.cena = None
        self._titulo = ""
        self.definir_unidade(1.0, "kN", "kN·m")
        self._desenhar()

    def definir_unidade(self, f: float, un_f: str, un_m: str) -> None:
        self.f, self.un_f, self.un_m = f, un_f, un_m
        for r, t in zip(self.rotulos, (f"N ({un_f}), compressão +", f"Mx ({un_m})", f"My ({un_m})")):
            r.setText(t)

    def calcular(self) -> None:
        f = self.f
        n, mx, my = self.n.value(), self.mx.value(), self.my.value()
        try:
            self.cena, self.tensoes = an.cena_servico(self.secao, n / f, mx / f, my / f, self.ecs.value())
        except ValueError as erro:
            self.grafico.setTitle(f"Tensão nas armaduras: {erro}", color=CORES.vermelho)
            return
        self._titulo = (f"Serviço (estádio II): N = {_br(n, 1)} {self.un_f}, Mx = {_br(mx)} e My = {_br(my)} "
                        f"{self.un_m}; σs em MPa, tração +")
        self._desenhar()

    def _desenhar(self) -> None:
        cena = getattr(self, "cena", None)
        if cena is None:
            self.vista.mostrar(None, "Tensão nas armaduras (ELS): informe N, Mx e My de serviço e Calcular")
            return
        self.vista.mostrar(cena, self._titulo, "ELS, estádio II", extremas=False)
        sig = [t for _x, _y, t in self.tensoes] or [0.0]
        p = cena.plano
        self.vista.info.setText(
            f"<b>Plano de deformação (ELS, estádio II)</b><br>ε = {_br(p.e0 * 1000, 3)}‰ + {_br(p.phi_x * 1000, 3)}‰/m·y"
            f" + {_br(p.phi_y * 1000, 3)}‰/m·x<br><br>σc,máx = {_br(cena.sigma_c_max / 1000)} MPa<br>"
            f"σs: de {_br(min(sig), 1)} a {_br(max(sig), 1)} MPa<br><br>"
            f"<span style='color:{CORES.texto_secundario}'>Armaduras: tração (+) e compressão (−), em MPa, como no "
            "TQS. Concreto colorido pela tensão de compressão, linear com o Ecs informado, sem resistir à tração "
            "(17.3.3.2); LN = linha neutra.</span>")
        g = self.grafico
        for x, y, s in self.tensoes:
            t = pg.TextItem(_br(s, 1), color=CORES.vermelho if s > 0 else CORES.texto, anchor=(-0.15, 1.15))
            t.setPos(x * 100.0, y * 100.0)
            g.addItem(t)
