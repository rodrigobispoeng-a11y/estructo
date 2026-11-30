"""Estilos da planta (pedido do Eng. Rodrigo, 10/11/2026 05h11): primeira página da Central de estilos do modelador
(plano em docs/interface/CENTRAL-ESTILOS-MODELADOR.md). Por ora os eixos de locação: altura da letra da bolha, raio
da bolha, tipo, espessura e cor da linha. Fica no projeto, pela pilha das configurações (como o estilo 3D).
"""
from __future__ import annotations

import copy
import dataclasses

from PySide6.QtCore import QLocale
from PySide6.QtGui import QColor, QUndoCommand
from PySide6.QtWidgets import (
    QColorDialog, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton,
    QVBoxLayout, QWidget,
)

from estructo.estilo_planta import FAIXAS, TIPOS_LINHA, EstiloPlanta
from estructo.modelo import Projeto
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

# cores de CAD mais usadas nos eixos; "Cor do tema" segue a vista clara ou escura
CORES_EIXO = (("Cor do tema", ""), ("Vermelho", "#FF0000"), ("Amarelo", "#FFFF00"), ("Verde", "#00FF00"),
              ("Ciano", "#00FFFF"), ("Azul", "#0000FF"), ("Magenta", "#FF00FF"), ("Cinza", "#808080"))
ROTULOS = {"eixo_texto_mm": "Altura da letra na bolha", "eixo_raio_bolha_mm": "Raio da bolha",
           "eixo_espessura_mm": "Espessura da linha"}


class SubstituirEstiloPlanta(QUndoCommand):
    def __init__(self, projeto: Projeto, estilo: EstiloPlanta) -> None:
        super().__init__("Alterar estilos da planta")
        self.projeto = projeto
        self.antes, self.depois = copy.deepcopy(projeto.estilo_planta), copy.deepcopy(estilo)

    def _aplicar(self, estilo) -> None:
        self.projeto.estilo_planta = copy.deepcopy(estilo)
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaEstilosPlanta(QDialog):
    def __init__(self, estilo: EstiloPlanta, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEstilosPlanta")
        self.setWindowTitle("Estilos da planta")
        self._original = copy.deepcopy(estilo)
        coluna = QVBoxLayout(self)
        aviso = QLabel("Medidas em mm no papel: o desenho acompanha a escala da vista. Textos, linhas e estilos de "
                       "vista entram nesta central nas próximas etapas.")
        aviso.setWordWrap(True)
        pintar(aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(aviso)
        caixa = QGroupBox("Eixos de locação")
        form = QFormLayout(caixa)
        self.campos: dict[str, QWidget] = {}
        for chave in ("eixo_texto_mm", "eixo_raio_bolha_mm", "eixo_espessura_mm"):
            campo = QDoubleSpinBox()
            campo.setRange(*FAIXAS[chave])
            campo.setDecimals(2)
            campo.setSingleStep(0.05 if chave == "eixo_espessura_mm" else 0.5)
            campo.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
            campo.setSuffix(" mm")
            campo.setValue(getattr(estilo, chave))
            campo.setObjectName(f"campo_{chave}")
            campo.valueChanged.connect(lambda *_: self._atualizar())
            self.campos[chave] = campo
            form.addRow(ROTULOS[chave], campo)
        tipo = QComboBox()
        tipo.addItems(TIPOS_LINHA)
        tipo.setCurrentText(estilo.eixo_tipo_linha)
        tipo.setObjectName("campo_eixo_tipo_linha")
        tipo.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.campos["eixo_tipo_linha"] = tipo
        form.addRow("Tipo de linha", tipo)
        cor = QComboBox()
        for nome, valor in CORES_EIXO:
            cor.addItem(nome, valor)
        if cor.findData(estilo.eixo_cor) < 0:
            cor.addItem(estilo.eixo_cor, estilo.eixo_cor)
        cor.setCurrentIndex(cor.findData(estilo.eixo_cor))
        cor.setObjectName("campo_eixo_cor")
        cor.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.campos["eixo_cor"] = cor
        outra = QPushButton("Outra cor…")
        outra.clicked.connect(self._outra_cor)
        linha_cor = QHBoxLayout()
        linha_cor.addWidget(cor, 1)
        linha_cor.addWidget(outra)
        form.addRow("Cor da linha e da bolha", linha_cor)
        coluna.addWidget(caixa)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._atualizar()

    def _outra_cor(self) -> None:
        atual = QColor(self.campos["eixo_cor"].currentData() or "#FF0000")
        escolhida = QColorDialog.getColor(atual, self, "Cor do eixo")
        if escolhida.isValid():
            self.definir_cor(escolhida.name().upper())

    def definir_cor(self, valor: str) -> None:
        cor = self.campos["eixo_cor"]
        if cor.findData(valor) < 0:
            cor.addItem(valor, valor)
        cor.setCurrentIndex(cor.findData(valor))

    def estilo(self) -> EstiloPlanta:
        # replace: os campos das outras janelas (estilo de cota, 11/11/2026) ficam como estavam
        return dataclasses.replace(self._original,
            eixo_texto_mm=round(self.campos["eixo_texto_mm"].value(), 2),
            eixo_raio_bolha_mm=round(self.campos["eixo_raio_bolha_mm"].value(), 2),
            eixo_espessura_mm=round(self.campos["eixo_espessura_mm"].value(), 2),
            eixo_tipo_linha=self.campos["eixo_tipo_linha"].currentText(),
            eixo_cor=self.campos["eixo_cor"].currentData() or "")

    def alterado(self) -> bool:
        return self.estilo() != self._original

    def _atualizar(self) -> None:
        erros = self.estilo().validar()
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado and not erros)
        self.barra.motivo.setText(erros[0].capitalize() if erros else "" if alterado else "Nada alterado")
