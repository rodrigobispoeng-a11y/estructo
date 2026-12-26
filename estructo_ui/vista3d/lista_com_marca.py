"""Lista com caixa de marcar em cada linha (caixas de corte salvas e grupos da janela 3D)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QListWidget, QListWidgetItem


class ListaComMarca(QListWidget):
    """O Qt avisa o clique na linha também quando ele só marcou a caixa dela. `linhaClicada` e `linhaDuploClicada` ficam
    para o clique fora da caixa."""
    linhaClicada = Signal(QListWidgetItem)
    linhaDuploClicada = Signal(QListWidgetItem)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._marcou = False                     # o aperto do mouse em curso mudou a marca
        self.itemChanged.connect(self._mudou)
        self.itemClicked.connect(lambda item: None if self._marcou else self.linhaClicada.emit(item))
        self.itemDoubleClicked.connect(lambda item: None if self._marcou else self.linhaDuploClicada.emit(item))

    def _mudou(self, _item) -> None:
        self._marcou = True

    def mousePressEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self._marcou = False
        super().mousePressEvent(evento)
