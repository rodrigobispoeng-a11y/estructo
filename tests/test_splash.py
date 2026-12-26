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


def test_recuperar_trabalho_fecha_a_tela_de_carregamento_e_fica_na_frente(qtbot, tmp_path):
    """03/12/2026: depois de uma queda a «Recuperar trabalho» abria atrás da tela de carregamento (sempre por cima)."""
    from PySide6.QtCore import QSettings
    from estructo_ui import preferencias as pref
    from estructo_ui import registro_falhas as rf
    from estructo_ui.janela_principal import JanelaPrincipal
    c = QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat)
    pref.gravar(c, pref.Preferencias(pasta_recuperacao=str(tmp_path / "rec")))
    jp = JanelaPrincipal(c)
    qtbot.addWidget(jp)
    jp.ligar_registro_de_falhas(rf.RegistroDeFalhas(tmp_path / "registro"), None, oferecer=False)
    splash = TelaCarregamento()
    qtbot.addWidget(splash)
    splash.show()
    assert splash.isVisible()
    vista = {}

    def aceitar(janela):
        janela.show()
        vista["splash_visivel"] = splash.isVisible()
        vista["janela_visivel"] = janela.isVisible()
        janela.close()
        return False

    jp.oferecer_recuperacao(None, aceitar=aceitar)
    assert vista == {"splash_visivel": False, "janela_visivel": True}


def test_fechar_telas_de_carregamento_sem_tela_aberta(qtbot):
    from estructo_ui.splash import fechar_telas_de_carregamento
    assert fechar_telas_de_carregamento() == 0
