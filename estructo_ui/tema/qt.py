"""Ponte entre os tokens do tema e o Qt: ícones e aplicação da folha de estilo."""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication

from estructo_ui.tema import TIPOGRAFIA, caminho_icone, folha_de_estilo


@lru_cache(maxsize=None)
def icone(nome: str) -> QIcon:
    return QIcon(str(caminho_icone(nome)))


def aplicar_tema(app: QApplication) -> None:
    app.setStyle("Fusion")  # base neutra e igual em todas as máquinas; a QSS faz o resto
    app.setFont(QFont(TIPOGRAFIA.familia, TIPOGRAFIA.tamanho_base_pt))
    app.setStyleSheet(folha_de_estilo())
