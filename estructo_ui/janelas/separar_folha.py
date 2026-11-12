"""Separar uma folha DXF em vários detalhes (P.2d): a folha importada se divide pela proximidade
(`estructo.desenho.separar_folha`); a janela mostra os grupos com a prévia de cada um, deixa trocar a folga, renomear
(duplo clique no nome) e desmarcar os que não entram. Só os marcados vão para a biblioteca."""
from __future__ import annotations

from PySide6.QtCore import QLocale, Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGraphicsScene, QGraphicsView,
                               QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QVBoxLayout)

from estructo.desenho import separar_folha as sf
from estructo_ui.janelas.detalhes_tipicos import desenhar_previa


class JanelaSepararFolha(QDialog):
    def __init__(self, folha, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Separar a folha {folha.nome}")
        self.setObjectName("janelaSepararFolha")
        self.resize(860, 520)
        self.folha = folha
        self.grupos: list = []
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.folga = QDoubleSpinBox()
        self.folga.setObjectName("folgaSeparar")
        self.folga.setRange(0.0, 50.0)
        self.folga.setDecimals(2)
        self.folga.setSingleStep(0.1)
        self.folga.setSuffix(" m")
        self.folga.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))   # vírgula decimal
        self.folga.setValue(sf.FOLGA_PADRAO)
        self.folga.setToolTip("Distância (m do objeto) que separa dois detalhes da folha; menor que ela, ficam juntos")
        self.folga.valueChanged.connect(lambda _v: self.separar())
        form.addRow("Folga entre detalhes", self.folga)
        coluna.addLayout(form)
        linha = QHBoxLayout()
        self.lista = QListWidget()
        self.lista.setObjectName("gruposFolha")
        self.lista.currentRowChanged.connect(lambda _r: self._mostrar())
        linha.addWidget(self.lista, 1)
        self.cena = QGraphicsScene(self)
        self.previa = QGraphicsView(self.cena)
        self.previa.setObjectName("previaGrupo")
        self.previa.scale(1, -1)
        self.previa.setBackgroundBrush(QBrush(QColor("#FFFFFF")))
        linha.addWidget(self.previa, 2)
        coluna.addLayout(linha, 1)
        self.resumo = QLabel("")
        self.resumo.setObjectName("resumoSeparar")
        coluna.addWidget(self.resumo)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Cadastrar os marcados")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        self.separar()

    def separar(self) -> None:
        self.grupos = sf.separar(self.folha, self.folga.value())
        self.lista.blockSignals(True)
        self.lista.clear()
        for g in self.grupos:
            item = QListWidgetItem(g.nome)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEditable)
            item.setCheckState(Qt.CheckState.Checked)
            item.setToolTip(f"{len(g.primitivas)} traço(s) e {len(g.anotacoes)} anotação(ões)")
            self.lista.addItem(item)
        self.lista.blockSignals(False)
        self.lista.setCurrentRow(0 if self.grupos else -1)
        folga = f"{self.folga.value():.2f}".replace(".", ",")
        self.resumo.setText(f"{len(self.grupos)} detalhe(s) na folha com a folga de {folga} m")
        self._mostrar()

    def _mostrar(self) -> None:
        self.cena.clear()
        k = self.lista.currentRow()
        if 0 <= k < len(self.grupos):
            desenhar_previa(self.cena, self.previa, self.grupos[k])

    def escolhidos(self) -> list:
        """Os detalhes marcados, com o nome da lista (o usuário pode ter trocado)."""
        saida = []
        for k, g in enumerate(self.grupos):
            item = self.lista.item(k)
            if item.checkState() == Qt.CheckState.Checked:
                g.nome = item.text().strip() or g.nome
                saida.append(g)
        return saida
