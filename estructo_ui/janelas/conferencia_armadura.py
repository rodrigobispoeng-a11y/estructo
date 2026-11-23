"""Tabela da conferência adotada × calculada (pedido do Eng. Rodrigo, 22/11/2026), comum aos editores de armadura.

Uma linha por posição: arranjo adotado, As adotada, As calculada (a do processamento), a razão e a combinação que
pediu a área (na dica da linha). O que não atende sai em vermelho com «✗» (estado nunca só por cor). Os números vêm de
`estructo.aplicacoes.conferencia_armadura`; aqui só a apresentação.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem

from estructo_ui.tema import CORES, CORES_ESCURO, tema_atual

COLUNAS = ("Posição", "Adotada", "As adot.\n(cm²)", "As calc.\n(cm²)", "Adot./calc.")


def _br(v: float | None, casas: int = 2) -> str:
    return "—" if v is None else f"{v:.{casas}f}".replace(".", ",")


class TabelaConferencia(QTableWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(0, len(COLUNAS), parent)
        self.setObjectName("tabelaConferencia")
        self.setHorizontalHeaderLabels(COLUNAS)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setWordWrap(False)
        cab = self.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.linhas: list = []

    def mostrar(self, linhas) -> None:
        self.linhas = list(linhas)
        self.setRowCount(len(self.linhas))
        cores = CORES_ESCURO if tema_atual() == "escuro" else CORES
        for i, ln in enumerate(self.linhas):
            atende = ln.atende
            simbolo = "✓ " if atende else ("✗ " if atende is False else "")
            situacao = (simbolo + _br(ln.razao)) if ln.razao is not None else ("✗ sem barras" if atende is False
                                                                                 else "sem cálculo")
            valores = (posicao_curta(ln.descricao), ln.arranjo.split(" c/")[0],      # o espaçamento está na grade
                       _br(ln.adotada), _br(ln.requerida), situacao)
            dica = (f"{ln.descricao}: As adotada {_br(ln.adotada)} cm², calculada {_br(ln.requerida)} cm²"
                    + (f" ({ln.combinacao})" if ln.combinacao else ""))
            for k, v in enumerate(valores):
                item = QTableWidgetItem(v)
                item.setToolTip(dica)
                if k >= 2:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if atende is False:
                    item.setForeground(QColor(cores.vermelho))
                elif atende and k == 4:
                    item.setForeground(QColor(cores.verde_ok))
                self.setItem(i, k, item)
        self.resizeRowsToContents()
        altura = self.horizontalHeader().height() + sum(self.rowHeight(i) for i in range(self.rowCount())) + 6
        self.setFixedHeight(max(altura, 60))


def posicao_curta(descricao: str) -> str:
    """«Malha inferior, barras paralelas a x» → «inferior ∥ x»; «Faixa transversal sob P1» → «faixa sob P1»."""
    return (descricao.replace("Malha ", "").replace(", barras paralelas a", " ∥")
            .replace("Faixa transversal sob", "faixa sob"))
