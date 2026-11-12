"""U.12a: visualizador da interação do pilar (proposta U.0, seção do visualizador; ADR-0011; D-233).

Uma tela, sem cálculo próprio: a superfície N-Mx-My em 3D com as combinações (verde dentro, vermelho fora) e as setas
da 2ª ordem (do ponto de 1ª ordem ao de Md,tot), a curva Mx-My no N da combinação escolhida (também desenhada no 3D)
e a curva N-M no plano do momento dela, mais a tabela das combinações com o aproveitamento a N constante (D-224).
Esforços na unidade da tela (tf, como o TQS; kN no cálculo). Faixa permanente: resultado ainda não comparado com o
TQS (a paridade é o U.8 e o gate G10P).
"""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget)

from estructo.pilares import vista as vp
from estructo.unidades import KN_POR_TF
from estructo_ui.pilares.curvas import nova_mx_my, nova_n_m
from estructo_ui.pilares.superficie3d import Vista3DInteracao
from estructo_ui.tema import CORES

CAMADAS = (("superficie", "Superfície de interação"), ("malha", "Meridianos e paralelos"),
           ("pontos", "Combinações"), ("setas", "Setas da 2ª ordem"), ("plano", "Curva Mx-My no N escolhido"))
UNIDADES = {"tf": (1.0 / KN_POR_TF, "tf", "tf·m"), "kN": (1.0, "kN", "kN·m")}
AVISO_TQS = "Resultado ainda não comparado com o TQS (paridade no U.8 e no gate G10P)."


def _fmt(v: float, casas: int = 2) -> str:
    if not math.isfinite(v):
        return "—"
    return f"{v:,.{casas}f}".replace(",", " ").replace(".", ",")


class VisualizadorInteracao(QWidget):
    def __init__(self, secao, solicitacoes, titulo: str = "Pilar", unidade: str = "tf", parent=None,
                 aviso_exemplo: str = "") -> None:
        """`solicitacoes` = [(nome, N, Mx1, My1, Mx, My), ...] em kN e kN·m no sistema do núcleo."""
        super().__init__(parent)
        self.setWindowTitle(f"{titulo} — interação N-Mx-My")
        self.secao = secao
        self.cena = vp.cena_interacao(secao, solicitacoes, n_theta=64, n_t=51)
        self._curvas: dict[int, tuple] = {}

        lateral = QWidget()
        lateral.setFixedWidth(300)
        col = QVBoxLayout(lateral)
        col.setContentsMargins(8, 8, 8, 8)
        grupo = QGroupBox("Seção e combinação")
        form = QFormLayout(grupo)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.resumo = QLabel(self._resumo_secao())
        self.resumo.setWordWrap(True)
        self.combinacao = QComboBox()
        for p in self.cena.pontos:
            self.combinacao.addItem(p.nome)
        self.unidade = QComboBox()
        for u in UNIDADES:
            self.unidade.addItem(u, u)
        self.unidade.setCurrentIndex(list(UNIDADES).index(unidade))
        self.situacao = QLabel()
        self.situacao.setWordWrap(True)
        form.addRow(self.resumo)
        form.addRow("Combinação", self.combinacao)
        form.addRow(self.situacao)
        form.addRow("Unidade dos esforços", self.unidade)
        col.addWidget(grupo)
        grupo_c = QGroupBox("Camadas do 3D")
        cc = QVBoxLayout(grupo_c)
        self.camadas: dict[str, QCheckBox] = {}
        for k, rot in CAMADAS:
            cb = QCheckBox(rot)
            cb.setChecked(True)
            cb.toggled.connect(self._camadas_mudaram)
            cc.addWidget(cb)
            self.camadas[k] = cb
        col.addWidget(grupo_c)
        legenda = QLabel(f"<span style='color:{CORES.verde_ok}'>●</span> dentro da superfície &nbsp; "
                         f"<span style='color:{CORES.vermelho}'>●</span> fora<br>"
                         f"<span style='color:{CORES.texto_secundario}'>○</span> 1ª ordem &nbsp; "
                         f"<span style='color:{CORES.ambar}'>➜</span> acréscimo da 2ª ordem (Md,tot)<br>"
                         "Número junto ao ponto: aproveitamento |M|/|MR| com N constante")
        legenda.setWordWrap(True)
        legenda.setObjectName("textoSecundario")
        col.addWidget(legenda)
        faixa = QLabel("⚠ " + (aviso_exemplo + " " if aviso_exemplo else "") + AVISO_TQS)
        faixa.setWordWrap(True)
        faixa.setStyleSheet(f"background:{CORES.ambar_fundo}; border:1px solid {CORES.ambar}; padding:6px;")
        col.addWidget(faixa)
        col.addStretch(1)

        self.vista3d = Vista3DInteracao()
        self.graf_mxmy = nova_mx_my()
        self.graf_nm = nova_n_m()
        for g in (self.graf_mxmy, self.graf_nm):
            g.setMinimumWidth(320)
        direita = QSplitter(Qt.Orientation.Vertical)
        direita.addWidget(self.graf_mxmy)
        direita.addWidget(self.graf_nm)
        topo = QSplitter(Qt.Orientation.Horizontal)
        topo.addWidget(self.vista3d)
        topo.addWidget(direita)
        topo.setSizes([680, 500])

        self.tabela = QTableWidget(0, 8)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabela.setAlternatingRowColors(True)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)

        centro = QSplitter(Qt.Orientation.Vertical)
        centro.addWidget(topo)
        centro.addWidget(self.tabela)
        centro.setSizes([620, 200])
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.addWidget(lateral)
        linha.addWidget(centro, 1)

        self.combinacao.currentIndexChanged.connect(self.atualizar)
        self.unidade.currentIndexChanged.connect(self.atualizar)
        self.tabela.currentCellChanged.connect(lambda r, *_: r >= 0 and self.combinacao.setCurrentIndex(r))
        self.atualizar()

    # ------------------------------------------------------------------ só chama o domínio
    def _resumo_secao(self) -> str:
        s = self.secao
        ext = s.extremos()
        b = float(ext[:, 0].max() - ext[:, 0].min())
        h = float(ext[:, 1].max() - ext[:, 1].min())
        rho = s.area_aco / s.area
        fis = sorted({bb.bitola_mm for bb in s.barras})
        return (f"Seção {b * 100:.0f} × {h * 100:.0f} cm, C{s.concreto.fck:g}<br>"
                f"{len(s.barras)} barras φ {', '.join(f'{f:g}' for f in fis)} mm<br>"
                f"As = {_fmt(s.area_aco * 1e4)} cm², ρ = {_fmt(rho * 100)} %")

    def selecionado(self) -> int:
        return max(self.combinacao.currentIndex(), 0)

    def curvas(self, k: int):
        """(curva Mx-My no N da combinação k, β do plano N-M, corte N-M), em kN; guardadas por combinação."""
        if k not in self._curvas:
            p = self.cena.pontos[k]
            mx, my = vp.curva_mx_my_fechada(self.secao, p.n)
            beta = vp.beta_do_ponto(p.mx, p.my, p.mx1, p.my1)
            self._curvas[k] = (mx, my, beta, vp.corte_n_m(self.cena.malha, beta))
        return self._curvas[k]

    def atualizar(self) -> None:
        if not self.cena.pontos:
            return
        k = self.selecionado()
        f, un_f, un_m = UNIDADES[self.unidade.currentData()]
        p = self.cena.pontos[k]
        mx, my, beta, (m_nm, n_nm) = self.curvas(k)
        self.vista3d.mostrar_interacao(self.cena, k, (mx, my), f, un_f, un_m)
        self.graf_mxmy.setTitle(f"Mx-My em N = {_fmt(p.n * f, 1)} {un_f} ({p.nome})", color=CORES.texto)
        self.graf_mxmy.mostrar(my * f, mx * f, [(p.nome, p.my1 * f, p.mx1 * f, p.my * f, p.mx * f, p.ok, True)],
                               (f"My ({un_m})", f"Mx ({un_m})"))
        m1 = float(vp.momento_na_direcao(p.mx1, p.my1, beta))
        mt = float(vp.momento_na_direcao(p.mx, p.my, beta))
        self.graf_nm.setTitle(f"N-M no plano do momento, β = {math.degrees(beta):.0f}°", color=CORES.texto)
        self.graf_nm.mostrar(m_nm * f, n_nm * f, [(p.nome, m1 * f, p.n * f, mt * f, p.n * f, p.ok, True)],
                             (f"M na direção β ({un_m})", f"N ({un_f}), compressão +"))
        if math.isfinite(p.aproveitamento):
            estado = "dentro da superfície" if p.ok else "FORA da superfície"
            self.situacao.setText(f"Aproveitamento {_fmt(p.aproveitamento, 3)} com N constante: {estado}.")
        else:
            self.situacao.setText("N fora dos limites resistentes da seção: FORA da superfície.")
        self.situacao.setStyleSheet(f"color:{CORES.verde_ok if p.ok else CORES.vermelho}; font-weight:600;")
        self._preencher_tabela(f, un_f, un_m)

    def _preencher_tabela(self, f: float, un_f: str, un_m: str) -> None:
        t = self.tabela
        t.blockSignals(True)
        t.setHorizontalHeaderLabels(["Combinação", f"N ({un_f})", f"Mx 1ª ({un_m})", f"My 1ª ({un_m})",
                                     f"Mx,tot ({un_m})", f"My,tot ({un_m})", "Aproveitamento", "Situação"])
        t.setRowCount(len(self.cena.pontos))
        for i, p in enumerate(self.cena.pontos):
            valores = [p.nome, _fmt(p.n * f), _fmt(p.mx1 * f), _fmt(p.my1 * f), _fmt(p.mx * f), _fmt(p.my * f),
                       _fmt(p.aproveitamento, 3), "OK" if p.ok else "NÃO ATENDE"]
            for j, v in enumerate(valores):
                item = QTableWidgetItem(v)
                if 1 <= j <= 6:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if j == 7:
                    item.setForeground(QColor(CORES.verde_ok if p.ok else CORES.vermelho))
                t.setItem(i, j, item)
        t.selectRow(self.selecionado())
        t.blockSignals(False)

    def _camadas_mudaram(self) -> None:
        self.vista3d.camadas = {k for k, cb in self.camadas.items() if cb.isChecked()}
        self.vista3d.redesenhar()


def exemplo() -> VisualizadorInteracao:
    """Pilar 25 × 60 cm, C30, 10φ16 (dados de exemplo, não de projeto), com quatro combinações de ELU: os momentos de
    1ª ordem e os totais com a 2ª ordem são valores ilustrativos, não saídas do cálculo."""
    from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
    xs, ys = (-0.085, 0.085), (-0.255, -0.085, 0.085, 0.255)
    barras = [Barra(x, y, 16.0) for x in xs for y in ys] + [Barra(0.0, -0.255, 16.0), Barra(0.0, 0.255, 16.0)]
    s = SecaoConcreto.retangular(Concreto(30), 0.25, 0.60, barras)
    t = KN_POR_TF
    comb = [("ELU1", 180 * t, 6.0 * t, 1.5 * t, 6.0 * t, 4.9 * t),
            ("ELU2", 150 * t, 14.0 * t, 1.2 * t, 14.0 * t, 3.6 * t),
            ("ELU3", 120 * t, -9.0 * t, 3.0 * t, -9.0 * t, 6.4 * t),
            ("ELU4", 210 * t, 3.0 * t, 5.5 * t, 3.0 * t, 11.5 * t)]
    return VisualizadorInteracao(s, comb, "P12 (exemplo)", aviso_exemplo="DADOS DE EXEMPLO: os momentos de 1ª e 2ª ordem são ilustrativos, não saídas do cálculo.")
