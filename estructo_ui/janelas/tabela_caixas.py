"""Tabela com caixas (número e lista) por linha criadas só nas linhas que aparecem (JA.8c, 19/12/2026).

Esquema de plotagem, Configuração do DWG e Estilos de plotagem têm 93 partes com 4 a 6 caixas cada: criar as ~560 caixas
de uma vez custava a maior parte da abertura (0,4–0,7 s na OBRA-7). Aqui a linha ganha as caixas quando fica visível (ao
mostrar, rolar ou redimensionar) ou quando alguém pede `cellWidget` dela. Os valores das linhas ainda sem caixas ficam
guardados e passam por uma caixa-modelo da coluna (fora da tela, sem sinais), para valerem as mesmas regras do Qt
(faixa, casas decimais, texto que não está na lista); `valor` e `definir` leem e gravam sem criar a linha."""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QComboBox, QTableWidget, QWidget

_VAZIO = object()


def _ler(w: QWidget):
    return w.currentText() if isinstance(w, QComboBox) else w.value()


def _gravar(w: QWidget, valor) -> None:
    if isinstance(w, QComboBox):
        w.setCurrentText(valor)
    else:
        w.setValue(valor)


class TabelaCaixas(QTableWidget):
    """`fabrica(i)` devolve {coluna: caixa nova} da linha i (com os sinais ligados); `depois(i)`, se houver, roda depois
    de a linha receber as caixas e os valores guardados."""

    def __init__(self, linhas: int, colunas: int, fabrica: Callable[[int], dict[int, QWidget]],
                 depois: Callable[[int], None] | None = None, pai: QWidget | None = None) -> None:
        super().__init__(linhas, colunas, pai)
        self._fabrica, self._depois = fabrica, depois
        self._criadas: set[int] = set()
        self._valores: dict[tuple[int, int], object] = {}
        self._habilitadas: dict[tuple[int, int], bool] = {}
        self._modelos: dict[int, QWidget] | None = None
        self._iniciais: dict[int, object] = {}
        # na 1ª vez que aparece, as colunas se ajustam às caixas das linhas visíveis (o `resizeColumnsToContents` do Qt
        # só olha as linhas visíveis, e antes de aparecer elas ainda não têm caixas)
        self.ajustar_colunas = True
        self._ajustada = False
        self.verticalScrollBar().valueChanged.connect(lambda _v: self.criar_visiveis())

    # --- caixas-modelo ------------------------------------------------------------------------------------------------
    def _modelo(self, j: int) -> QWidget:
        if self._modelos is None:
            self._modelos = self._fabrica(0)
            for coluna, w in self._modelos.items():
                w.blockSignals(True)
                w.setParent(self)               # some com a tabela; escondida, fora das células
                w.hide()
                self._iniciais[coluna] = _ler(w)
        return self._modelos[j]

    def _normalizar(self, i: int, j: int, valor):
        """O valor como a caixa da célula ficaria com ele (`setValue`/`setCurrentText` do Qt)."""
        w = self._modelo(j)
        anterior = self._valores.get((i, j), self._iniciais[j])
        _gravar(w, anterior)
        _gravar(w, valor)
        return _ler(w)

    # --- linhas -------------------------------------------------------------------------------------------------------
    def criada(self, i: int) -> bool:
        return i in self._criadas

    def criar_linha(self, i: int) -> None:
        if i in self._criadas or not 0 <= i < self.rowCount():
            return
        self._criadas.add(i)
        for j, w in self._fabrica(i).items():
            super().setCellWidget(i, j, w)
            if (i, j) in self._habilitadas:
                w.setEnabled(self._habilitadas.pop((i, j)))
            valor = self._valores.pop((i, j), _VAZIO)
            if valor is not _VAZIO:
                _gravar(w, valor)
        if self._depois is not None:
            self._depois(i)

    def criar_visiveis(self) -> None:
        if not self.rowCount():
            return
        altura = self.viewport().height()
        primeira = self.rowAt(0)
        ultima = self.rowAt(max(0, altura - 1))
        primeira = 0 if primeira < 0 else primeira
        ultima = self.rowCount() - 1 if ultima < 0 else ultima
        for i in range(primeira, ultima + 1):
            self.criar_linha(i)

    def cellWidget(self, i: int, j: int):                       # noqa: N802 (nome do Qt)
        self.criar_linha(i)
        return super().cellWidget(i, j)

    # --- valores sem criar a linha ------------------------------------------------------------------------------------
    def valor(self, i: int, j: int):
        if i in self._criadas:
            return _ler(super().cellWidget(i, j))
        self._modelo(j)
        return self._valores.get((i, j), self._iniciais[j])

    def definir(self, i: int, j: int, valor) -> None:
        if i in self._criadas:
            _gravar(super().cellWidget(i, j), valor)
        else:
            self._valores[(i, j)] = self._normalizar(i, j, valor)

    def habilitar(self, i: int, j: int, sim: bool) -> None:
        if i in self._criadas:
            super().cellWidget(i, j).setEnabled(sim)
        else:
            self._habilitadas[(i, j)] = sim

    # --- eventos ------------------------------------------------------------------------------------------------------
    def showEvent(self, evento) -> None:                         # noqa: N802
        super().showEvent(evento)
        self.criar_visiveis()
        if self.ajustar_colunas and not self._ajustada:
            self._ajustada = True
            self.resizeColumnsToContents()

    def resizeEvent(self, evento) -> None:                       # noqa: N802
        super().resizeEvent(evento)
        if self.isVisible():
            self.criar_visiveis()

    def setRowCount(self, linhas: int) -> None:                  # noqa: N802
        if linhas != self.rowCount():
            self._criadas = {i for i in self._criadas if i < linhas}
            self._valores = {k: v for k, v in self._valores.items() if k[0] < linhas}
            self._habilitadas = {k: v for k, v in self._habilitadas.items() if k[0] < linhas}
        super().setRowCount(linhas)

