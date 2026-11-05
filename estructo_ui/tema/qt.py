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


@lru_cache(maxsize=None)
def icone_claro(nome: str, cor: str = "#FFFFFF") -> QIcon:
    """Ícone redesenhado numa cor clara, para fundos escuros (barra azul-marinho)."""
    from PySide6.QtCore import QByteArray, Qt
    from PySide6.QtGui import QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer

    texto = caminho_icone(nome).read_text(encoding="utf-8")
    texto = texto.replace('stroke="#1E2633"', f'stroke="{cor}"')
    renderizador = QSvgRenderer(QByteArray(texto.encode("utf-8")))
    imagem = QPixmap(96, 96)  # 2× para telas de alta densidade
    imagem.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(imagem)
    renderizador.render(pintor)
    pintor.end()
    imagem.setDevicePixelRatio(2.0)
    return QIcon(imagem)
