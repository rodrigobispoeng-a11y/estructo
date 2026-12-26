"""Tela de carregamento do Estructo (splash).

A arte (`tema/splash.png`, gerada por `tools/splash/gerar_splash.py`) traz o painel marinho, o
logotipo e o edifício; a mensagem de etapa e a barra de progresso são desenhadas aqui por cima,
no painel da esquerda, nas mesmas posições da prévia aprovada.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QSplashScreen, QWidget

from estructo_ui.tema import CORES

ARQUIVO_ARTE = Path(__file__).resolve().parent / "tema" / "splash.png"
LARGURA_ARTE = 1920          # coordenadas de referência da arte (a tela é escalada)


def _pixmap_ajustado() -> QPixmap:
    """Arte escalada para ~55% da largura da tela disponível (entre 760 e 1280 px)."""
    arte = QPixmap(str(ARQUIVO_ARTE))
    tela = QGuiApplication.primaryScreen()
    largura = 960
    if tela is not None:
        largura = int(min(1280, max(760, tela.availableGeometry().width() * 0.55)))
    if arte.isNull():
        vazio = QPixmap(largura, largura * 9 // 16)
        vazio.fill(QColor(CORES.marinho))
        return vazio
    return arte.scaledToWidth(largura, Qt.TransformationMode.SmoothTransformation)


class TelaCarregamento(QSplashScreen):
    """Splash com mensagem de etapa e barra de progresso (0 a 100)."""

    def __init__(self) -> None:
        super().__init__(_pixmap_ajustado())
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self._mensagem = "Iniciando o Estructo…"
        self._progresso = 0

    @property
    def progresso(self) -> int:
        return self._progresso

    @property
    def mensagem(self) -> str:
        return self._mensagem

    def avancar(self, progresso: int, mensagem: str | None = None) -> None:
        self._progresso = max(0, min(100, int(progresso)))
        if mensagem:
            self._mensagem = mensagem
        self.repaint()
        app = QApplication.instance()
        if app is not None:
            app.processEvents()

    def drawContents(self, painter: QPainter) -> None:  # noqa: N802 (API do Qt)
        e = self.pixmap().width() / LARGURA_ARTE
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        fonte = QFont("Segoe UI")
        fonte.setPixelSize(max(11, round(26 * e)))
        fonte.setWeight(QFont.Weight.Medium)
        painter.setFont(fonte)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(QRectF(136 * e, 868 * e, 560 * e, 44 * e),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._mensagem)
        x, y, w, h = 136 * e, 928 * e, 470 * e, max(3.0, 8 * e)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#5E728C"))
        painter.drawRoundedRect(QRectF(x, y, w, h), h / 2, h / 2)
        if self._progresso > 0:
            painter.setBrush(QColor(CORES.selecao_vista))
            painter.drawRoundedRect(QRectF(x, y, w * self._progresso / 100, h), h / 2, h / 2)


def fechar_telas_de_carregamento() -> int:
    """Fecha a tela de carregamento ainda visível (pedido do Eng. Rodrigo de 03/12/2026).

    A tela fica sempre por cima (WindowStaysOnTopHint) e o `finish` só a fecha depois que a janela principal aparece;
    um diálogo modal aberto nesse meio tempo (a «Recuperar trabalho» depois de uma queda, a licença na primeira
    abertura) ficava atrás dela. Quem abre um diálogo na partida chama isto antes. Devolve quantas fechou."""
    app = QApplication.instance()
    if app is None:
        return 0
    fechadas = 0
    for w in app.topLevelWidgets():
        if isinstance(w, QSplashScreen) and w.isVisible():
            w.close()
            fechadas += 1
    return fechadas


def trazer_para_frente(janela: QWidget) -> None:
    """Põe a janela em primeiro plano e com o foco (sem o sempre por cima, para não cobrir outros programas)."""
    janela.raise_()
    janela.activateWindow()
