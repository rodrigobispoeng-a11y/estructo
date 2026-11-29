"""Janela «Editar faixa de estribos» como a do TQS V26 (VIEE, levantamento de 28/11/2026): trecho, bitola, espaçamento,
número de ramos (2, 4, 6), tipo (Normal, Fechado, Em C = o «Duplo C» do TQS), «Calcular s» e «Calcular ø» pela
exigência do dimensionamento e a comparação As × As,ref (cm²/m, todos os ramos)."""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel,
                               QPushButton)

from estructo.desenho.ferros import BITOLAS
from estructo.vigas import juncao as jc


class JanelaFaixaEstribos(QDialog):
    def __init__(self, faixa: dict, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Editar faixa de estribos")
        self.faixa = faixa
        form = QFormLayout(self)
        form.addRow(f"Trecho de {faixa['s0']:.2f} a {faixa['s1']:.2f} m".replace(".", ","), None)
        self.bitolas = [b for b in BITOLAS.get(faixa.get("aco") or "60A", BITOLAS["60A"]) if 5.0 <= b <= 16]
        self.bitola = QComboBox()
        self.bitola.setObjectName("bitolaFaixa")
        for b in self.bitolas:
            self.bitola.addItem(f"{b:g}".replace(".", ","), b)
        self.bitola.setCurrentIndex(max(0, self.bitola.findData(faixa["phi"])))
        self.espacamento = QDoubleSpinBox()
        self.espacamento.setObjectName("espacamentoFaixa")
        self.espacamento.setRange(5.0, 60.0)
        self.espacamento.setDecimals(1)
        self.espacamento.setSingleStep(0.5)
        self.espacamento.setSuffix(" cm")
        self.espacamento.setValue(float(faixa["s"]))
        self.ramos = QComboBox()
        self.ramos.setObjectName("ramosFaixa")
        for n in (2, 4, 6):
            self.ramos.addItem(str(n), n)
        self.ramos.setCurrentIndex(max(0, self.ramos.findData(int(faixa.get("ramos") or 2))))
        self.tipo = QComboBox()
        self.tipo.setObjectName("tipoFaixa")
        for t in jc.TIPOS_FAIXA:
            self.tipo.addItem("Duplo C (em C)" if t == "Em C" else t, t)
        self.tipo.setCurrentIndex(max(0, self.tipo.findData(faixa.get("tipo") or "Normal")))
        calc_s, calc_phi = QPushButton("Calcular s"), QPushButton("Calcular ø")
        calc_s.setObjectName("calcularS")
        calc_phi.setObjectName("calcularPhi")
        calc_s.clicked.connect(self.calcular_s)
        calc_phi.clicked.connect(self.calcular_phi)
        tem_ref = faixa.get("por_ramo") is not None
        for b in (calc_s, calc_phi):
            b.setEnabled(tem_ref)
            if not tem_ref:
                b.setToolTip("Sem o dimensionamento da faixa")
        self.comparacao = QLabel()
        self.comparacao.setObjectName("comparacaoAs")
        linha_phi = QHBoxLayout()
        linha_phi.addWidget(self.bitola, 1)
        linha_phi.addWidget(calc_phi)
        linha_s = QHBoxLayout()
        linha_s.addWidget(self.espacamento, 1)
        linha_s.addWidget(calc_s)
        form.addRow("Bitola (mm)", linha_phi)
        form.addRow("Espaçamento (C/)", linha_s)
        form.addRow("Ramos", self.ramos)
        form.addRow("Tipo", self.tipo)
        form.addRow(self.comparacao)
        for sinal in (self.bitola.currentIndexChanged, self.espacamento.valueChanged, self.ramos.currentIndexChanged):
            sinal.connect(lambda *_: self._comparar())
        self._comparar()
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        form.addRow(botoes)

    def as_ref(self) -> float | None:
        """cm²/m exigidos, todos os ramos: por_ramo·ramos·100."""
        pr = self.faixa.get("por_ramo")
        return None if pr is None else pr * self.ramos.currentData() * 100.0

    def _comparar(self) -> None:
        as_ = jc.as_por_metro(self.bitola.currentData(), self.ramos.currentData(), self.espacamento.value())
        ref = self.as_ref()
        texto = f"As = {as_:.2f} cm²/m"
        if ref is not None:
            texto += f"   ×   As,ref = {ref:.2f} cm²/m"
        self.comparacao.setText(texto.replace(".", ","))
        self.comparacao.setStyleSheet("color: #C62828;" if ref is not None and as_ < ref - 1e-9 else "")

    def calcular_s(self) -> None:
        pr = self.faixa.get("por_ramo")
        if pr is not None:
            self.espacamento.setValue(jc.s_para_referencia(self.bitola.currentData(), pr,
                                                           float(self.faixa.get("s_max") or 60.0)))

    def calcular_phi(self) -> None:
        pr = self.faixa.get("por_ramo")
        if pr is None:
            return
        phi = jc.phi_para_referencia(self.espacamento.value(), pr, self.bitolas, self.faixa.get("phi_max"))
        if phi is None:
            self.comparacao.setText(self.comparacao.text() + "   (nenhuma bitola atende com esse s)")
            return
        self.bitola.setCurrentIndex(self.bitola.findData(phi))

    def valores(self) -> dict:
        return {"phi": self.bitola.currentData(), "s": self.espacamento.value(), "ramos": self.ramos.currentData(),
                "tipo": self.tipo.currentData()}
