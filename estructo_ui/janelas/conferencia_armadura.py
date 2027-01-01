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

ALTURA_COMPACTA = 380          # px
POSICAO_NUMA_LINHA = 10        # letras na coluna da posição da barra lateral
COLUNAS = ("Posição", "Adotada", "As adot.\n(cm²)", "As calc.\n(cm²)", "Adot./calc.")


def _br(v: float | None, casas: int = 2) -> str:
    return "—" if v is None else f"{v:.{casas}f}".replace(".", ",")


class TabelaConferencia(QTableWidget):
    def __init__(self, parent=None, compacta: bool = False) -> None:
        """`compacta`: na barra lateral do editor (300 px), a posição fica com a sobra e quebra de linha."""
        super().__init__(0, len(COLUNAS), parent)
        self.setObjectName("tabelaConferencia")
        self.setHorizontalHeaderLabels(COLUNAS)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setWordWrap(compacta)
        cab = self.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents if compacta else QHeaderView.ResizeMode.Stretch)
        if compacta:
            cab.setMinimumSectionSize(20)
            self.setToolTip("As em cm². Adot./calc. menor que 1,00 = armadura abaixo da calculada.")
            self.setStyleSheet("QTableView::item{padding:1px 2px} QHeaderView::section{padding:3px 2px}")
            cab.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            self.setHorizontalHeaderLabels((*COLUNAS[:2], "As\nadot.", "As\ncalc.", "Adot./\ncalc."))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded if compacta
                                         else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.compacta = compacta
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
            posicao = posicao_curta(ln.descricao)
            if self.compacta and len(posicao) > POSICAO_NUMA_LINHA:       # «Cobertura, estribos/m»: o Qt corta em vez de quebrar
                posicao = posicao.replace(", ", ",\n", 1)
            valores = (posicao, ln.arranjo.split(" c/")[0],      # o espaçamento está na grade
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
        self._ajustar_altura()
        ruim = next((i for i, ln in enumerate(self.linhas) if ln.atende is False), None)
        if ruim is not None:                          # na viga de muitos vãos a tabela rola: a falta fica à vista
            self.scrollToItem(self.item(ruim, 0))

    def resizeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().resizeEvent(evento)
        if evento.size().width() != evento.oldSize().width():      # a altura fixa também gera este evento
            self._ajustar_altura()

    def _ajustar_altura(self) -> None:
        """A tabela inteira à vista, sem rolagem (na barra lateral, até `ALTURA_COMPACTA`); a largura muda a quebra."""
        self.resizeRowsToContents()
        altura = self.horizontalHeader().sizeHint().height() + sum(self.rowHeight(i) for i in range(self.rowCount())) + 6
        self.setFixedHeight(max(min(altura, ALTURA_COMPACTA) if self.compacta else altura, 60))


def posicao_curta(descricao: str) -> str:
    """«Malha inferior, barras paralelas a x» → «inferior ∥ x»; «Faixa transversal sob P1» → «faixa sob P1»; «Positivo do vão 1 que
    chega a V2, embaixo» → «vão 1 até V2, embaixo». O texto inteiro fica na dica da linha."""
    return (descricao.replace("Malha ", "").replace(", barras paralelas a", " ∥")
            .replace("Faixa transversal sob", "faixa sob").replace(", malha ", ", ").replace(" (por ramo)", "")
            .replace(" (cm²/m por ramo)", "/m").replace("pele (cm² por face)", "pele por face").replace("Ancoragem em ", "âncora ")
            .replace("Trecho de ", "").replace(" m, e", ", e").replace("Positivo do vão ", "vão ").replace(" que chega a ", " até ").removeprefix("Apoio ").removeprefix("Lance "))
