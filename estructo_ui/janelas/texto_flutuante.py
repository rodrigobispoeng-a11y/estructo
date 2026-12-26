"""Caixa flutuante do texto (pedido de 11/11/2026 18h30): dois cliques num texto da planta abrem, junto do cursor, os
campos do texto (conteúdo, altura, fonte, negrito, itálico, cor e ângulo). Aplicar grava no modelo (Ctrl+Z desfaz);
Esc fecha sem mudar. Vale para os desenhos com texto (Texto, Nota, Título, Chamada, Tag). Sem cálculo de engenharia.
"""
from __future__ import annotations

import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFormLayout, QHBoxLayout, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from estructo.modelo.comandos import ALTURA_TEXTO_MINIMA_MM
from estructo.modelo.elementos import FONTES_DESENHO

TIPOS_COM_TEXTO = ("Texto", "Nota", "Título", "Chamada", "Tag")
COM_ANGULO = ("Texto", "Nota")          # os outros se orientam pela linha de chamada ou ficam na horizontal


class CaixaTextoFlutuante(QDialog):
    """Os campos do desenho; `campos()` devolve só o que mudou."""
    aplicado = Signal(dict)

    def __init__(self, desenho, cor_padrao: str, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Tool)
        self.setObjectName("caixaTextoFlutuante")
        self.setWindowTitle(f"{desenho.tipo}: {desenho.nome or 'texto'}")
        self.desenho = desenho
        self._cor = desenho.cor or ""
        self._cor_padrao = cor_padrao
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(8, 8, 8, 8)
        self.texto = QPlainTextEdit(desenho.texto)
        self.texto.setObjectName("textoConteudo")
        self.texto.setFixedHeight(70)
        coluna.addWidget(self.texto)
        forma = QFormLayout()
        self.altura = QDoubleSpinBox()
        self.altura.setObjectName("textoAltura")
        self.altura.setRange(ALTURA_TEXTO_MINIMA_MM, 100.0)
        self.altura.setDecimals(3)
        self.altura.setSingleStep(0.5)
        self.altura.setSuffix(" mm")
        self.altura.setValue(desenho.altura_texto)
        forma.addRow("Altura (papel)", self.altura)
        self.fonte = QComboBox()
        self.fonte.setObjectName("textoFonte")
        self.fonte.addItems(FONTES_DESENHO)
        if desenho.fonte not in FONTES_DESENHO:
            self.fonte.addItem(desenho.fonte)
        self.fonte.setCurrentText(desenho.fonte)
        forma.addRow("Fonte", self.fonte)
        estilo = QHBoxLayout()
        self.negrito = QCheckBox("Negrito")
        self.negrito.setChecked(desenho.negrito)
        self.italico = QCheckBox("Itálico")
        self.italico.setChecked(desenho.italico)
        estilo.addWidget(self.negrito)
        estilo.addWidget(self.italico)
        forma.addRow("", estilo)
        self.botao_cor = QPushButton()
        self.botao_cor.setObjectName("textoCor")
        self.botao_cor.clicked.connect(self._escolher_cor)
        self.botao_padrao = QPushButton("Da layer")
        self.botao_padrao.setToolTip("Volta à cor da layer (esquema de plotagem)")
        self.botao_padrao.clicked.connect(lambda: self._definir_cor(""))
        linha_cor = QHBoxLayout()
        linha_cor.addWidget(self.botao_cor, 1)
        linha_cor.addWidget(self.botao_padrao)
        forma.addRow("Cor", linha_cor)
        self.angulo = QDoubleSpinBox()
        self.angulo.setObjectName("textoAngulo")
        self.angulo.setRange(-360.0, 360.0)
        self.angulo.setDecimals(2)
        self.angulo.setSuffix("°")
        self.angulo.setValue(math.degrees(desenho.angulo))
        if desenho.tipo in COM_ANGULO:
            forma.addRow("Ângulo", self.angulo)
        else:
            self.angulo.setVisible(False)
        coluna.addLayout(forma)
        # Valores como a caixa os mostra (arredondados): só o que o usuário mexer difere deles (revisão J.16).
        self._mostrados = {"altura_texto": self.altura.value(), "angulo": self.angulo.value()}
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Apply
                                  | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Apply).setText("Aplicar")
        botoes.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(self.aplicar)
        botoes.accepted.connect(self._ok)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        self._definir_cor(self._cor)

    def _definir_cor(self, cor: str) -> None:
        self._cor = cor
        mostrada = cor or self._cor_padrao
        self.botao_cor.setText(cor.upper() if cor else "Da layer")
        self.botao_cor.setStyleSheet(f"background: {mostrada}; color: "
                                     f"{'#000000' if QColor(mostrada).lightness() > 128 else '#FFFFFF'};")

    def _escolher_cor(self) -> None:
        cor = QColorDialog.getColor(QColor(self._cor or self._cor_padrao), self, "Cor do texto")
        if cor.isValid():
            self._definir_cor(cor.name().upper())

    def campos(self) -> dict:
        """Só os campos que mudaram (vazio: nada a gravar). Texto vazio não vale (fica o anterior)."""
        d = self.desenho
        novos = {"texto": self.texto.toPlainText(), "fonte": self.fonte.currentText(),
                 "negrito": self.negrito.isChecked(), "italico": self.italico.isChecked(), "cor": self._cor}
        if self.altura.value() != self._mostrados["altura_texto"]:
            novos["altura_texto"] = round(self.altura.value(), 4)
        if d.tipo in COM_ANGULO and self.angulo.value() != self._mostrados["angulo"]:
            novos["angulo"] = math.radians(self.angulo.value())
        if not novos["texto"].strip():
            novos.pop("texto")
        saida = {}
        for campo, valor in novos.items():
            atual = getattr(d, campo)
            igual = abs(atual - valor) < 1e-9 if isinstance(valor, float) else atual == valor
            if not igual:
                saida[campo] = valor
        return saida

    def aplicar(self) -> None:
        campos = self.campos()
        if campos:
            self.aplicado.emit(campos)

    def _ok(self) -> None:
        self.aplicar()
        self.accept()
