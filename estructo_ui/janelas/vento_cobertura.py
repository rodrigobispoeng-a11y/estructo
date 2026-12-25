"""Grupo «Vento na cobertura e nas paredes» da aba Vento, só no edifício metálico (MET.21c2 e MET.21e, D-3078, D-3110 e D-3111)."""
from __future__ import annotations

import copy
from html import escape

from PySide6.QtCore import QLocale, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QLabel, QVBoxLayout

from estructo.modelo import pre_moldado as pm
from estructo.modelo.vento import FAIXA_CPI, Vento

# NBR 6123:2023, 6.3.2.1 a) e b) e 6.3.2.2
ABERTURAS = (("Faces opostas ou todas permeáveis", (0.2, -0.3)),
             ("Quatro faces igualmente permeáveis", (0.0, -0.3)),
             ("Estanque, com janelas fixas", (0.0, -0.2)))
PELAS_LANCADAS = "Pelas aberturas lançadas"
DIGITADO = "Abertura dominante (digitar)"


class GrupoVentoCobertura(QGroupBox):
    alterado = Signal()

    def __init__(self, vento: Vento) -> None:
        super().__init__("Vento na cobertura e nas paredes")
        self.setObjectName("ventoCobertura")
        caixa = QVBoxLayout(self)
        self.ligado = QCheckBox("Levar a pressão do vento no telhado às terças")
        self.ligado.setObjectName("ventoNaCobertura")
        self.ligado.setChecked(vento.cobertura)
        caixa.addWidget(self.ligado)
        self.paredes = QCheckBox("Levar a pressão do vento nas paredes aos pilares")
        self.paredes.setObjectName("ventoNasParedes")
        self.paredes.setChecked(vento.paredes)
        caixa.addWidget(self.paredes)
        form = QFormLayout()
        caixa.addLayout(form)
        self.aberturas = QComboBox()
        self.aberturas.setObjectName("aberturasCpi")
        self._opcoes = list(ABERTURAS)
        for texto, valores in ABERTURAS:
            self.aberturas.addItem(texto, valores)
        self.aberturas.addItem(DIGITADO, None)
        self.aberturas.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.aberturas.setMinimumContentsLength(24)
        self.cpi_max, self.cpi_min = self._campo(vento.cpi_max, "cpiMax"), self._campo(vento.cpi_min, "cpiMin")
        form.addRow("Aberturas do edifício", self.aberturas)
        form.addRow("Pressão interna: cpi maior", self.cpi_max)
        form.addRow("Pressão interna: cpi menor", self.cpi_min)
        self.quadro = QLabel()
        self.quadro.setObjectName("quadroVentoCobertura")
        self.quadro.setWordWrap(True)
        caixa.addWidget(self.quadro)
        self._pela_abertura()
        self.aberturas.currentIndexChanged.connect(self._escolheu)
        for c in (self.cpi_max, self.cpi_min):
            c.valueChanged.connect(self._digitou)
        for c in (self.ligado, self.paredes):
            c.toggled.connect(self._mudou)
        self._mudou()

    @staticmethod
    def _campo(valor: float, nome: str) -> QDoubleSpinBox:
        c = QDoubleSpinBox()
        c.setObjectName(nome)
        c.setRange(*FAIXA_CPI)
        c.setDecimals(2)
        c.setSingleStep(0.1)
        c.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
        c.setValue(valor)
        return c

    def valores(self) -> tuple[bool, float, float, bool]:
        return self.ligado.isChecked(), round(self.cpi_max.value(), 2), round(self.cpi_min.value(), 2), self.paredes.isChecked()

    def carregar(self, vento: Vento) -> None:
        for campo, v in ((self.cpi_max, vento.cpi_max), (self.cpi_min, vento.cpi_min)):
            campo.setValue(v)
        self.ligado.setChecked(vento.cobertura)
        self.paredes.setChecked(vento.paredes)

    def _pela_abertura(self) -> None:
        par = self.valores()[1:3]
        k = next((k for k, (_t, v) in enumerate(self._opcoes) if v == par), len(self._opcoes))
        antes = self.aberturas.blockSignals(True)
        self.aberturas.setCurrentIndex(k)
        self.aberturas.blockSignals(antes)

    def _escolheu(self) -> None:
        k = self.aberturas.currentIndex()
        if k < len(self._opcoes):
            for campo, v in zip((self.cpi_max, self.cpi_min), self._opcoes[k][1]):
                campo.blockSignals(True)
                campo.setValue(v)
                campo.blockSignals(False)
        else:
            self.cpi_max.setFocus()
        self._mudou()

    def _digitou(self) -> None:
        self._pela_abertura()
        self._mudou()

    def _mudou(self) -> None:
        for w in (self.aberturas, self.cpi_max, self.cpi_min, self.quadro):
            w.setEnabled(self.ligado.isChecked() or self.paredes.isChecked())
        self.alterado.emit()

    def _oferecer_as_lancadas(self, edificio) -> None:
        """A opção com os cpi das portas e janelas do fechamento que podem ficar abertas (MET.20h, D-3362)."""
        from estructo.analitico import vento_paredes as vpa
        par = vpa.cpi_a_adotar(edificio)
        opcoes = [*ABERTURAS, *([(PELAS_LANCADAS, par)] if par is not None else [])]
        if opcoes == self._opcoes:
            return
        antes = self.aberturas.blockSignals(True)
        if len(self._opcoes) > len(ABERTURAS):
            self.aberturas.removeItem(len(ABERTURAS))
        if par is not None:
            self.aberturas.insertItem(len(ABERTURAS), PELAS_LANCADAS, par)
        self.aberturas.blockSignals(antes)
        self._opcoes = opcoes
        self._pela_abertura()

    def mostrar(self, edificio, vento: Vento) -> None:
        """Os coeficientes do telhado e das paredes lançados, com o vento da tela."""
        from estructo.analitico import vento_cobertura as vcb, vento_paredes as vpa
        e = copy.copy(edificio)
        e.tipo_estrutura, e.vento = pm.METALICA, vento
        self._oferecer_as_lancadas(e)
        if not (vento.cobertura or vento.paredes):
            self.quadro.setText("")
            return
        if vento.cpi_min > vento.cpi_max:
            self.quadro.setText("O cpi menor não pode passar do maior.")
            return
        if not vento.informado:
            self.quadro.setText("Informe V0 para calcular o vento no telhado e nas paredes.")
            return
        partes = [f"<b>{escape(titulo)}</b><br>Ce pela NBR 6123:2023:<br>" + "<br>".join(f"{escape(a)}: {escape(t)}" for a, t in linhas)
                  for titulo, linhas in (*vcb.quadro(e), *vpa.quadro(e))]
        if vento.cobertura:
            achadas, avisos = vcb.coberturas(e)
            partes += [escape(a) for a in avisos]
            if not achadas and not avisos:
                partes.append("Sem terças lançadas: o vento na cobertura aparece aqui depois de lançá-las.")
        partes += [escape(a) for a in vpa.paredes(e)[1]] if vento.paredes else []
        partes += [escape(a) for a in vpa.da_abertura_dominante(e)]
        self.quadro.setText("<br><br>".join(partes))
