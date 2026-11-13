"""P.12c: calculadora de bloco sobre estacas isolado (aba Calculadora da etapa Ferramentas, botão `calculadora.bloco`).

Entrada à esquerda (arranjo padrão, estaca, bloco, pilar retangular centrado, materiais e esforços característicos por
caso: G, Q, vento 0° e vento 90°); "Calcular" monta o bloco (`blocos.arranjos.bloco_padrao`), gera as combinações
(`blocos.cargas.gerar`, ELU e característica) e abre o visualizador do Q.8a à direita, que faz o cálculo. A tela
não calcula: só monta a entrada. Espaçamento e folga de borda vêm dos critérios do catálogo (padrões).
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QPushButton, QScrollArea,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo.fundacoes.blocos import arranjos as ar
from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.blocos.criterios import parametros
from estructo_ui.blocos.visualizador import VisualizadorBloco

CASOS = (("G", cg.PERMANENTE, None), ("Q", cg.VARIAVEL, None), ("Vento 0°", cg.VENTO, 0.0),
         ("Vento 90°", cg.VENTO, 90.0))
COLUNAS = ("N", "Mx", "My", "Vx", "Vy")
PADRAO_CASOS = {"G": (1100.0, 0.0, 30.0, 0.0, 0.0), "Q": (400.0, 0.0, 10.0, 0.0, 0.0),
                "Vento 0°": (0.0, 0.0, 90.0, 25.0, 0.0), "Vento 90°": (0.0, -90.0, 0.0, 0.0, 25.0)}


def _numero(minimo, maximo, valor, casas=2, sufixo="") -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setValue(valor)
    if sufixo:
        s.setSuffix(f" {sufixo}")
    return s


class CalculadoraBloco(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora — bloco sobre estacas")
        self.resize(1500, 900)
        crit = parametros()
        self.visualizador: VisualizadorBloco | None = None

        entrada = QWidget()
        col = QVBoxLayout(entrada)
        g_est = QGroupBox("Estacas")
        f = QFormLayout(g_est)
        self.n = QComboBox()
        for n in ar.CATALOGO:
            self.n.addItem(str(n), n)
        self.arranjo = QComboBox()
        self.n.currentIndexChanged.connect(self._arranjos)
        self.diametro = _numero(0.2, 2.0, 0.40, 2, "m")
        self.fator = _numero(2.0, 6.0, crit.espacamento_min_d, 2, "× D")
        self.adm_c = _numero(0.0, 1e5, 900.0, 0, "kN")
        self.adm_t = _numero(0.0, 1e5, 150.0, 0, "kN")
        f.addRow("Quantidade", self.n)
        f.addRow("Arranjo", self.arranjo)
        f.addRow("Diâmetro", self.diametro)
        f.addRow("Espaçamento entre eixos", self.fator)
        f.addRow("Admissível à compressão", self.adm_c)
        f.addRow("Admissível à tração", self.adm_t)
        g_blo = QGroupBox("Bloco, pilar e materiais")
        f2 = QFormLayout(g_blo)
        self.altura = _numero(0.3, 5.0, 1.10, 2, "m")
        self.embutimento = _numero(0.0, 0.3, 0.05, 2, "m")
        self.bx = _numero(0.1, 5.0, 0.60, 2, "m")
        self.by = _numero(0.1, 5.0, 0.40, 2, "m")
        self.fck = _numero(20.0, 90.0, 25.0, 0, "MPa")
        self.cobrimento = _numero(0.02, 0.10, 0.05, 3, "m")
        f2.addRow("Altura h", self.altura)
        f2.addRow("Embutimento das estacas", self.embutimento)
        f2.addRow("Pilar bx", self.bx)
        f2.addRow("Pilar by", self.by)
        f2.addRow("fck", self.fck)
        f2.addRow("Cobrimento", self.cobrimento)
        g_car = QGroupBox("Esforços característicos no topo do bloco (kN, kN·m)")
        v = QVBoxLayout(g_car)
        self.tabela = QTableWidget(len(CASOS), len(COLUNAS))
        self.tabela.setVerticalHeaderLabels([c[0] for c in CASOS])
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for i, (nome, _, _) in enumerate(CASOS):
            for j, val in enumerate(PADRAO_CASOS[nome]):
                self.tabela.setItem(i, j, QTableWidgetItem(f"{val:g}"))
        self.tabela.setFixedHeight(150)
        nota = QLabel("Convenção: N > 0 compressão; My > 0 comprime +x; Mx > 0 comprime −y.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        v.addWidget(self.tabela)
        v.addWidget(nota)
        self.calcular_bt = QPushButton("Calcular")
        self.calcular_bt.setDefault(True)
        self.calcular_bt.clicked.connect(self.calcular)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        for w in (g_est, g_blo, g_car, self.calcular_bt, self.erro):
            col.addWidget(w)
        col.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFixedWidth(340)

        self.area = QWidget()
        self._layout_area = QVBoxLayout(self.area)
        self._layout_area.setContentsMargins(0, 0, 0, 0)
        lay = QHBoxLayout(self)
        lay.addWidget(rolagem)
        lay.addWidget(self.area, 1)
        self.n.setCurrentIndex(list(ar.CATALOGO).index(4))
        self._arranjos()
        self.calcular()

    def _arranjos(self) -> None:
        self.arranjo.clear()
        for a in ar.CATALOGO[self.n.currentData()]:
            self.arranjo.addItem(a.nome, a)

    def casos(self) -> list[cg.CasoCarga]:
        saida = []
        for i, (nome, tipo, direcao) in enumerate(CASOS):
            vals = []
            for j in range(len(COLUNAS)):
                item = self.tabela.item(i, j)
                try:
                    vals.append(float((item.text() if item else "0").replace(",", ".") or 0))
                except ValueError as erro:
                    raise ValueError(f"{nome}, {COLUNAS[j]}: número inválido") from erro
            if not any(vals):
                continue
            N, Mx, My, Vx, Vy = vals
            saida.append(cg.CasoCarga(nome, tipo, {"P1": Esforcos(N=N, Mx=Mx, My=My, Vx=Vx, Vy=Vy)},
                                      direcao=direcao))
        return saida

    def bloco(self):
        return ar.bloco_padrao(self.arranjo.currentData(), self.diametro.value(), self.altura.value(), self.bx.value(),
                               self.by.value(), fator=self.fator.value(), folga=parametros().folga_borda,
                               embutimento=self.embutimento.value(), fck=self.fck.value(),
                               cobrimento=self.cobrimento.value(), adm_compressao=self.adm_c.value() or None,
                               adm_tracao=self.adm_t.value() or None)

    def calcular(self) -> None:
        try:
            bloco = self.bloco()
            casos = self.casos()
            if not casos:
                raise ValueError("informe ao menos um caso de carga")
            combs, avisos = cg.gerar(casos, finalidades=(cg.ELU, cg.CARACTERISTICA))
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            return
        self.erro.setText("\n".join(f"⚠ {a}" for a in avisos))
        if self.visualizador is not None:
            self._layout_area.removeWidget(self.visualizador)
            self.visualizador.deleteLater()
        self.visualizador = VisualizadorBloco(bloco, combs)
        self._layout_area.addWidget(self.visualizador)
