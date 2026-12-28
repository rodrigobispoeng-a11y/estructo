"""Fatia 1 (17/11/2026): resultados do dimensionamento das vigas do pavimento (Dimensionamento › Vigas › Resultados).

Uma linha por seção de cálculo de cada viga (V.5): Md, As calculada e adotada, VSd e os estribos, e a flecha de cada
vão pela grelha (D-287) com o limite. Valores na unidade de apresentação do projeto. Só mostra: o cálculo é
`estructo.vigas.processamento` (sem Qt).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHeaderView, QLabel, QListWidget, QTableWidget, QTableWidgetItem, QVBoxLayout)

from estructo import unidades as un
from estructo.vigas import processamento as vp
from estructo_ui.textos_tela import nas_unidades_da_tela

COLUNAS = vp.COLUNAS_RESULTADOS


def linhas(proc, nomes_pav: dict | None = None) -> list[tuple[str, ...]]:
    """As linhas da tabela na unidade de apresentação do projeto (sem Qt; o texto é `vigas.processamento`, M.3c)."""
    return vp.linhas_resultados(proc, un.unidade_de_apresentacao("momento"), un.unidade_de_apresentacao("forca"))


class JanelaResultadosVigas(QDialog):
    def __init__(self, proc, nome_pavimento: str, parent=None):
        super().__init__(parent)
        self.setObjectName("resultadosVigas")
        self.setWindowTitle(f"Resultados das vigas • {nome_pavimento}")
        col = QVBoxLayout(self)
        col.addWidget(QLabel(f"<b>{nome_pavimento}</b>: esforços da grelha do pavimento, dimensionamento pela "
                             "NBR 6118:2023 (motor do VigaCalc/FNSvigas). Sem 2ª ordem e sem estabilidade global."))
        dados = linhas(proc)
        self.tabela = QTableWidget(len(dados), len(COLUNAS))
        self.tabela.setObjectName("tabelaResultadosVigas")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        for i, ln in enumerate(dados):
            for j, t in enumerate(ln):
                it = QTableWidgetItem(t)
                if 1 < j < 8:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(i, j, it)
        col.addWidget(self.tabela, 1)
        col.addWidget(QLabel("Avisos do cálculo"))
        self.avisos = QListWidget()
        for a in proc.avisos:
            self.avisos.addItem(nas_unidades_da_tela(a))
        for vp in proc.vigas.values():
            for a in vp.avisos:
                self.avisos.addItem(nas_unidades_da_tela(f"{vp.nome}: {a}"))
        col.addWidget(self.avisos)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)
        self.resize(1200, 520)
