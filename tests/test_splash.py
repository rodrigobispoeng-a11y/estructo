"""Tela de carregamento (splash): arte presente, escala e barra de progresso."""
from PySide6.QtGui import QImage

from estructo_ui.splash import ARQUIVO_ARTE, TelaCarregamento


def test_arte_existe_em_16_9():
    img = QImage(str(ARQUIVO_ARTE))
    assert not img.isNull()
    assert (img.width(), img.height()) == (1920, 1080)


def test_splash_escala_e_progresso(qtbot):
    s = TelaCarregamento()
    qtbot.addWidget(s)
    pm = s.pixmap()
    assert 760 <= pm.width() <= 1280
    assert abs(pm.width() / pm.height() - 16 / 9) < 0.01
    s.avancar(150, "Montando a janela principal…")
    assert s.progresso == 100 and s.mensagem == "Montando a janela principal…"
    s.avancar(-5)
    assert s.progresso == 0 and s.mensagem == "Montando a janela principal…"


def test_splash_desenha_barra_no_painel(qtbot):
    """A barra preenchida usa a cor de seleção do tema, no painel marinho à esquerda."""
    s = TelaCarregamento()
    qtbot.addWidget(s)
    s.avancar(100)
    img = s.grab().toImage()
    e = img.width() / 1920
    cor = img.pixelColor(int(300 * e), int(932 * e))
    assert (cor.red(), cor.green(), cor.blue()) == (0x0B, 0xC8, 0xAF)
