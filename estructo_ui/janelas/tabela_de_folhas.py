"""Tabela de folhas com o submenu dos elementos (LF.1, Eng. Rodrigo, 25/12/2026: «cada folha terá um submenu recolhido
que apresenta os elementos que fazem parte daquela folha»): a lista de emissão e a janela Emitir.

A seta ao lado da folha (ou → e ← no teclado) abre e recolhe uma linha logo abaixo dela, com os elementos em grupos.
Tudo nasce recolhido e os elementos só são procurados ao abrir. Enquanto nada está aberto, a linha da tabela é a da
folha; quem percorre as linhas usa `linhas_de_folhas`, que pula as dos elementos."""
from __future__ import annotations

import html

from PySide6.QtCore import QItemSelectionModel, QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QLabel, QPushButton, QSizePolicy, QStyle, QStyleOptionViewItem, QTableWidget, QTableWidgetItem,
)

from estructo.desenho.elementos_da_folha import SEM_QUANTIDADE, ElementosDasFolhas, aviso_sem_elementos
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar

PAPEL_FOLHA = Qt.ItemDataRole.UserRole + 20        # id da folha, na célula da seta
PAPEL_DETALHE = Qt.ItemDataRole.UserRole + 21      # id da folha, na linha dos elementos
EXPANDIR, RECOLHER = "Expandir todas", "Recolher todas"
DICA_SETA = "Mostra ou recolhe os elementos da folha (→ e ← no teclado)"


def texto_dos_elementos(grupos, folha) -> str:
    """Um grupo por linha: «Vigas (3): V1, V2=V3»."""
    if not grupos:
        return html.escape(aviso_sem_elementos(folha))
    return "<br>".join(
        f"<b>{html.escape(g.rotulo)}{'' if g.rotulo in SEM_QUANTIDADE else f' ({g.quantidade})'}:</b> "
        f"{html.escape(', '.join(g.nomes))}" for g in grupos)


class _Elementos(QLabel):
    """O texto dos elementos; não pede largura (as colunas são as da tabela), só a altura para a largura dela."""

    def __init__(self, texto: str, pai) -> None:
        super().__init__(texto, pai)
        self.setObjectName("elementosDaFolha")
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        pintar(self, lambda: f"background:{CORES.fundo_campo_somente_leitura}; color:{CORES.texto}; "
                             "padding:6px 12px 6px 34px;")

    def sizeHint(self) -> QSize:
        return QSize(0, super().sizeHint().height())

    minimumSizeHint = sizeHint


class TabelaDeFolhas(QTableWidget):
    def __init__(self, linhas: int, colunas: int, edificio, coluna_seta: int = 0, pai=None) -> None:
        super().__init__(linhas, colunas, pai)
        self.edificio, self.coluna_seta = edificio, coluna_seta
        self.elementos = ElementosDasFolhas(edificio)
        self.abertas: set[str] = set()
        self._folhas: dict[str, object] = {}
        self._corrente: tuple | None = None
        self.setIconSize(QSize(14, 14))
        self.botao_todas = QPushButton(EXPANDIR)
        self.botao_todas.setObjectName("expandirFolhas")
        self.botao_todas.setToolTip("Mostra ou recolhe os elementos de todas as folhas da lista")
        self.botao_todas.setAutoDefault(False)
        self.botao_todas.clicked.connect(self.alternar_todas)
        self._relogio = QTimer(self, singleShot=True, interval=0)
        self._relogio.timeout.connect(self.ajustar_alturas)
        self.horizontalHeader().sectionResized.connect(lambda *_: self._relogio.start())
        self.horizontalHeader().geometriesChanged.connect(self._relogio.start)

    # --- montagem ------------------------------------------------------------------------
    def recomecar(self, linhas: int) -> None:
        """Limpa as linhas para listar de novo; as folhas abertas voltam abertas em `concluir`."""
        atual = self.item(self.currentRow(), self.coluna_seta)
        self._corrente = (atual.data(PAPEL_FOLHA) or atual.data(PAPEL_DETALHE), self.currentColumn()) if atual else None
        self.clearSpans()
        self.setRowCount(0)
        self.setRowCount(linhas)
        self._folhas.clear()

    def por_folha(self, linha: int, folha) -> None:
        """A linha (com as células já postas) é a da `folha`: ganha a seta."""
        item = self.item(linha, self.coluna_seta)
        item.setData(PAPEL_FOLHA, folha.id)
        item.setIcon(icone("seta_direita"))
        if not item.toolTip():
            item.setToolTip(DICA_SETA)
        self._folhas[folha.id] = folha

    def concluir(self) -> None:
        """Depois de listar: reabre as folhas que estavam abertas."""
        for folha_id in [i for i in self.abertas if i in self._folhas]:
            self._inserir(folha_id)
        if self._corrente is not None and self._corrente[0] in self._folhas:      # o teclado continua de onde estava
            self.selectionModel().setCurrentIndex(
                self.model().index(self.linha_da_folha(self._corrente[0]), self._corrente[1]),
                QItemSelectionModel.SelectionFlag.NoUpdate)
        self._atualizar_botao()

    # --- linhas --------------------------------------------------------------------------
    def folha_da_linha(self, linha: int) -> str | None:
        item = self.item(linha, self.coluna_seta)
        return item.data(PAPEL_FOLHA) if item is not None else None

    def linhas_de_folhas(self) -> list[int]:
        return [r for r in range(self.rowCount()) if self.folha_da_linha(r) is not None]

    def linha_da_folha(self, folha_id: str) -> int:
        return next((r for r in range(self.rowCount()) if self.folha_da_linha(r) == folha_id), -1)

    # --- abrir e recolher ----------------------------------------------------------------
    def alternar(self, folha_id: str) -> None:
        self.definir_aberta(folha_id, folha_id not in self.abertas)

    def definir_aberta(self, folha_id: str, aberta: bool) -> None:
        if folha_id not in self._folhas or aberta == (folha_id in self.abertas):
            return
        if aberta:
            self.abertas.add(folha_id)
            self._inserir(folha_id)
        else:
            self.abertas.discard(folha_id)
            linha = self.linha_da_folha(folha_id)
            self._sem_sinais(lambda: self.removeRow(linha + 1))
            self._por_seta(linha, False)
        self._atualizar_botao()

    def alternar_todas(self) -> None:
        abrir = not self._todas_abertas()
        self.setUpdatesEnabled(False)
        try:
            for folha_id in list(self._folhas):
                self.definir_aberta(folha_id, abrir)
        finally:
            self.setUpdatesEnabled(True)

    def _todas_abertas(self) -> bool:
        return bool(self._folhas) and self._folhas.keys() <= self.abertas

    def _atualizar_botao(self) -> None:
        self.botao_todas.setText(RECOLHER if self._todas_abertas() else EXPANDIR)
        self.botao_todas.setEnabled(bool(self._folhas))

    def _sem_sinais(self, fazer) -> None:
        antes = self.blockSignals(True)
        try:
            fazer()
        finally:
            self.blockSignals(antes)

    def _por_seta(self, linha: int, aberta: bool) -> None:
        item = self.item(linha, self.coluna_seta)
        self._sem_sinais(lambda: item.setIcon(icone("seta_baixo" if aberta else "seta_direita")))

    def _inserir(self, folha_id: str) -> None:
        linha, folha = self.linha_da_folha(folha_id), self._folhas[folha_id]

        def por():
            self.insertRow(linha + 1)
            for k in range(self.columnCount()):
                item = QTableWidgetItem()
                item.setFlags(Qt.ItemFlag.NoItemFlags)       # fora da seleção (Ctrl+A, Shift) e do teclado
                item.setData(PAPEL_DETALHE, folha_id)
                self.setItem(linha + 1, k, item)
            self.setSpan(linha + 1, 0, 1, self.columnCount())
            self.setCellWidget(linha + 1, 0, _Elementos(texto_dos_elementos(self.elementos.da_folha(folha), folha),
                                                        self))
        self._sem_sinais(por)
        self._por_seta(linha, True)
        self._ajustar_altura(linha + 1)

    def _ajustar_altura(self, linha: int) -> None:
        widget = self.cellWidget(linha, 0)
        if widget is not None:
            self.setRowHeight(linha, widget.heightForWidth(max(self.horizontalHeader().length(), 200)) + 1)

    def ajustar_alturas(self) -> None:
        for r in range(self.rowCount()):
            self._ajustar_altura(r)

    # --- mouse e teclado -----------------------------------------------------------------
    def _retangulo_da_seta(self, indice) -> QRect:
        opcao = QStyleOptionViewItem()
        self.initViewItemOption(opcao)
        opcao.rect = self.visualRect(indice)
        self.itemDelegateForIndex(indice).initStyleOption(opcao, indice)
        return self.style().subElementRect(QStyle.SubElement.SE_ItemViewItemDecoration, opcao, self)

    def _seta_em(self, ponto: QPoint) -> str | None:
        """O id da folha cuja seta está no ponto (com 4 px de folga dos lados e a altura toda da linha)."""
        indice = self.indexAt(ponto)
        if not indice.isValid() or indice.column() != self.coluna_seta:
            return None
        folha_id = self.folha_da_linha(indice.row())
        seta = self._retangulo_da_seta(indice)
        return folha_id if folha_id and seta.left() - 4 <= ponto.x() <= seta.right() + 4 else None

    def mousePressEvent(self, evento) -> None:
        folha_id = self._seta_em(evento.position().toPoint()) if evento.button() == Qt.MouseButton.LeftButton else None
        if folha_id is None:
            super().mousePressEvent(evento)
        else:
            self.alternar(folha_id)

    def mouseDoubleClickEvent(self, evento) -> None:
        folha_id = self._seta_em(evento.position().toPoint())
        if folha_id is None:
            super().mouseDoubleClickEvent(evento)
        else:                                                # dois cliques rápidos na seta: abre e recolhe
            self.alternar(folha_id)

    def keyPressEvent(self, evento) -> None:
        folha_id = self.folha_da_linha(self.currentRow())
        if folha_id and evento.key() in (Qt.Key.Key_Right, Qt.Key.Key_Left) and not evento.modifiers() & (
                Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier):
            self.definir_aberta(folha_id, evento.key() == Qt.Key.Key_Right)
        else:
            super().keyPressEvent(evento)
