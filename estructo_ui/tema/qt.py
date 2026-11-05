"""Ponte entre os tokens do tema e o Qt: ícones e aplicação da folha de estilo."""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from estructo_ui.tema import CORES, TIPOGRAFIA, caminho_icone, folha_de_estilo


@lru_cache(maxsize=None)
def icone(nome: str) -> QIcon:
    return QIcon(str(caminho_icone(nome)))


def paleta_clara() -> QPalette:
    """Paleta a partir dos tokens. A QSS não cobre tudo (páginas do QWizard, fundos internos de
    diálogos): sem ela, o Fusion usa a paleta do sistema, que no Windows em modo escuro deixa
    fundo escuro com o texto escuro da QSS."""
    c = CORES
    paleta = QPalette()
    R = QPalette.ColorRole
    for papel, cor in ((R.Window, c.fundo_janela), (R.WindowText, c.texto), (R.Base, c.fundo_campo),
                       (R.AlternateBase, c.fundo_painel), (R.Text, c.texto), (R.Button, c.fundo_janela),
                       (R.ButtonText, c.texto), (R.ToolTipBase, c.fundo_vista), (R.ToolTipText, c.texto),
                       (R.PlaceholderText, c.texto_desabilitado), (R.Highlight, c.selecao_lista),
                       (R.HighlightedText, c.selecao_lista_texto), (R.Link, c.petroleo),
                       (R.BrightText, c.marinho_texto), (R.Light, c.fundo_vista), (R.Midlight, c.borda),
                       (R.Mid, c.borda_forte), (R.Dark, c.texto_secundario), (R.Shadow, c.texto)):
        paleta.setColor(papel, QColor(cor))
    for papel in (R.WindowText, R.Text, R.ButtonText):
        paleta.setColor(QPalette.ColorGroup.Disabled, papel, QColor(c.texto_desabilitado))
    return paleta


def aplicar_tema(app: QApplication) -> None:
    # O tema é claro mesmo com o Windows em modo escuro (barra de título e paleta do sistema)
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyle("Fusion")  # base neutra e igual em todas as máquinas; a QSS faz o resto
    app.setPalette(paleta_clara())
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
