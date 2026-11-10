"""J.3b: janela "Dados de furos em vigas" (PLA-09, pedido de 09/11/2026 15h21): identificação, formato retangular
ou circular, largura (ou diâmetro) e altura, referência pelo topo, eixo ou base com a distância (o "H" do título),
posição ao longo da viga e a linha de chamada do título. Medidas na tela em cm; no modelo, m.
"""
from __future__ import annotations

from PySide6.QtCore import QLocale
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout, QWidget,
)

from estructo.modelo.elementos import FORMATOS_FURO, REFERENCIAS_FURO, FuroViga, validar_furo_viga
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES


def _cm(minimo: float, maximo: float, valor: float) -> QDoubleSpinBox:
    campo = QDoubleSpinBox()
    campo.setRange(minimo, maximo)
    campo.setDecimals(1)
    campo.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    campo.setSuffix(" cm")
    campo.setValue(valor * 100)
    return campo


class JanelaFuroViga(QDialog):
    def __init__(self, furo: FuroViga, viga, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaFuroViga")
        self.setWindowTitle("Dados de furos em vigas")
        self._furo, self._viga = furo, viga
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.nome = QLineEdit(furo.nome)
        self.formato = QComboBox()
        self.formato.addItems(FORMATOS_FURO)
        self.formato.setCurrentText(furo.formato)
        self.largura = _cm(0.1, 1000.0, furo.largura)
        self.altura = _cm(0.1, 1000.0, furo.altura)
        self.referencia = QComboBox()
        self.referencia.addItems(REFERENCIAS_FURO)
        self.referencia.setCurrentText(furo.referencia)
        self.distancia = _cm(-1000.0, 1000.0, furo.distancia)
        self.posicao = _cm(0.0, 100000.0, furo.posicao)
        self.chamada = QCheckBox("Linha de chamada até o título")
        self.chamada.setChecked(furo.chamada)
        self.rotulo_largura = QLabel("Largura")
        form.addRow("Identificação", self.nome)
        form.addRow("Formato", self.formato)
        form.addRow(self.rotulo_largura, self.largura)
        form.addRow("Altura", self.altura)
        form.addRow("Referência", self.referencia)
        form.addRow("Distância da referência (H)", self.distancia)
        form.addRow(f"Posição ao longo da {viga.nome}", self.posicao)
        form.addRow(self.chamada)
        coluna.addLayout(form)
        self.previa = QLabel()
        self.previa.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.previa)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        for campo in (self.largura, self.altura, self.distancia, self.posicao):
            campo.valueChanged.connect(lambda *_: self._atualizar())
        for campo in (self.formato, self.referencia):
            campo.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.nome.textChanged.connect(lambda *_: self._atualizar())
        self.chamada.toggled.connect(lambda *_: self._atualizar())
        self._atualizar()

    def furo(self) -> FuroViga:
        f = self._furo
        return FuroViga(self.nome.text().strip(), f.id, f.viga_id, round(self.posicao.value() / 100, 4),
                        self.formato.currentText(), round(self.largura.value() / 100, 4),
                        round(self.altura.value() / 100, 4), self.referencia.currentText(),
                        round(self.distancia.value() / 100, 4), self.chamada.isChecked(), f.deslocamento_titulo,
                        f.revisao)

    def _atualizar(self) -> None:
        circular = self.formato.currentText() == "Circular"
        self.rotulo_largura.setText("Diâmetro" if circular else "Largura")
        self.altura.setEnabled(not circular)
        furo = self.furo()
        erros = validar_furo_viga(furo, self._viga, "furo")
        self.previa.setText(f"Na planta: {furo.titulo()}")
        self.barra.botao_aplicar.setEnabled(not erros)
        self.barra.motivo.setText(erros[0].mensagem if erros else "")
