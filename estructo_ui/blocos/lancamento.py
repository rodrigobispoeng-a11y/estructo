"""Q.2b2: lançar o bloco sobre estacas na planta, sob um ou vários pilares (Modelagem › Fundação).

A janela escolhe os pilares (os selecionados na planta já vêm marcados), o número de estacas e o arranjo do catálogo
(`fundacoes.blocos.arranjos`), o diâmetro e a altura (automática pela D-211 ou informada). O bloco é montado pelo
domínio (`modelo.blocos.bloco_sob_pilares`) e entra no modelo pelo comando `criar`, com desfazer. A tela não calcula.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLabel, QListWidget,
    QListWidgetItem, QVBoxLayout, QWidget)

from estructo.fundacoes.blocos import arranjos as ar


class DialogoBloco(QDialog):
    """Pilares que nascem na planta, arranjo e estaca. `bloco(edificio, pavimento_id, nome)` monta o bloco."""

    def __init__(self, pilares, selecionados=(), parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Bloco sobre estacas")
        col = QVBoxLayout(self)
        col.addWidget(QLabel("Pilares que nascem no bloco"))
        self.lista = QListWidget()
        for p in pilares:
            item = QListWidgetItem(p.nome)
            item.setData(Qt.ItemDataRole.UserRole, p.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if p.id in selecionados else Qt.CheckState.Unchecked)
            self.lista.addItem(item)
        self.lista.setMaximumHeight(140)
        col.addWidget(self.lista)
        form = QFormLayout()
        self.n = QComboBox()
        for n in ar.CATALOGO:
            self.n.addItem(f"{n} estaca{'s' if n > 1 else ''}", n)
        self.n.setCurrentIndex(list(ar.CATALOGO).index(4))
        self.arranjo = QComboBox()
        self.n.currentIndexChanged.connect(self._arranjos)
        self._arranjos()
        self.diametro = QDoubleSpinBox()
        self.diametro.setRange(0.15, 3.0)
        self.diametro.setDecimals(2)
        self.diametro.setSingleStep(0.05)
        self.diametro.setValue(0.40)
        self.diametro.setSuffix(" m")
        self.altura_auto = QCheckBox("Altura automática (bloco rígido, D-211)")
        self.altura_auto.setChecked(True)
        self.altura = QDoubleSpinBox()
        self.altura.setRange(0.30, 5.0)
        self.altura.setDecimals(2)
        self.altura.setSingleStep(0.05)
        self.altura.setValue(0.80)
        self.altura.setSuffix(" m")
        self.altura.setEnabled(False)
        self.altura_auto.toggled.connect(lambda v: self.altura.setEnabled(not v))
        form.addRow("Estacas", self.n)
        form.addRow("Arranjo", self.arranjo)
        form.addRow("Diâmetro", self.diametro)
        form.addRow(self.altura_auto)
        form.addRow("Altura", self.altura)
        col.addLayout(form)
        nota = QLabel("Espaçamento e folga de borda pelos critérios de Blocos; origem no centro dos pilares.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        col.addWidget(nota)
        self.erro = QLabel()
        self.erro.setObjectName("textoErro")
        self.erro.setWordWrap(True)
        col.addWidget(self.erro)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)

    def _arranjos(self) -> None:
        self.arranjo.clear()
        for a in ar.CATALOGO[self.n.currentData()]:
            self.arranjo.addItem(a.nome, a)

    def pilares_escolhidos(self) -> list[str]:
        return [self.lista.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.lista.count())
                if self.lista.item(i).checkState() == Qt.CheckState.Checked]

    def bloco(self, edificio, pavimento_id: str, nome: str, criterios=None):
        """Bloco do domínio com as escolhas da janela (ValueError com o motivo se não der). `criterios`: os
        `ParametrosBlocos` efetivos do projeto (espaçamento e folga de borda)."""
        from estructo.modelo.blocos import bloco_sob_pilares
        return bloco_sob_pilares(edificio, pavimento_id, self.pilares_escolhidos(), self.arranjo.currentData(),
                                 self.diametro.value(), nome=nome,
                                 altura=None if self.altura_auto.isChecked() else self.altura.value(),
                                 criterios=criterios)
