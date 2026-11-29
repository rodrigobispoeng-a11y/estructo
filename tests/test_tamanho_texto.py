"""IU.3 (pedido de 28/11/2026, «tamanho de texto»): tamanho do texto da interface nas Configurações."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QSettings

from estructo_ui import preferencias as pref
from estructo_ui.tema import TAMANHOS_TEXTO, TIPOGRAFIA, definir_tamanho_texto, folha_de_estilo, tamanho_texto_atual


@pytest.fixture
def restaura_tamanho():
    antes = tamanho_texto_atual()
    yield
    definir_tamanho_texto(antes)
    # a folha de estilo do app também volta (senão os testes seguintes do mesmo processo herdam 11 pt)
    from PySide6.QtWidgets import QApplication

    from estructo_ui.tema.qt import aplicar_tema
    if QApplication.instance() is not None:
        aplicar_tema(QApplication.instance(), tamanho_texto=antes)


def test_tamanhos_e_padrao():
    assert TAMANHOS_TEXTO["Pequeno"][0] == 9          # o tamanho de antes
    assert [v[0] for v in TAMANHOS_TEXTO.values()] == [9, 10, 11]
    assert pref.Preferencias().tamanho_texto == "Médio"


def test_definir_tamanho_muda_a_folha_de_estilo_e_a_altura_do_ribbon(restaura_tamanho):
    from estructo_ui.ribbon import ALTURA_RIBBON, altura_ribbon
    definir_tamanho_texto("Pequeno")
    assert altura_ribbon() == ALTURA_RIBBON
    assert "font-size: 9pt" in folha_de_estilo()
    definir_tamanho_texto("Grande")
    assert (TIPOGRAFIA.tamanho_base_pt, TIPOGRAFIA.tamanho_titulo_pt, TIPOGRAFIA.tamanho_aba_ribbon_pt) == (11, 13, 12)
    assert "font-size: 11pt" in folha_de_estilo() and tamanho_texto_atual() == "Grande"
    assert altura_ribbon() > ALTURA_RIBBON
    with pytest.raises(ValueError):
        definir_tamanho_texto("Enorme")


def test_preferencia_gravada_e_lida_com_tolerancia(tmp_path):
    cfg = QSettings(str(tmp_path / "p.ini"), QSettings.Format.IniFormat)
    pref.gravar(cfg, pref.Preferencias(tamanho_texto="Grande"))
    assert pref.ler(cfg).tamanho_texto == "Grande"
    cfg.setValue("preferencias/tamanho_texto", "Enorme")
    assert pref.ler(cfg).tamanho_texto == "Médio"


def test_janela_de_configuracoes_e_aplicacao_sem_reiniciar(qtbot, restaura_tamanho, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.configuracoes import JanelaConfiguracoes
    janela = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(janela)
    dialogo = JanelaConfiguracoes(pref.Preferencias(tamanho_texto="Pequeno"), janela.registro, janela)
    qtbot.addWidget(dialogo)
    combo = dialogo.tamanho_texto
    assert [combo.itemData(i) for i in range(combo.count())] == list(TAMANHOS_TEXTO)
    assert combo.currentData() == "Pequeno"
    combo.setCurrentIndex(combo.findData("Grande"))
    assert dialogo.preferencias().tamanho_texto == "Grande"
    from estructo_ui.ribbon import altura_ribbon
    janela.aplicar_tamanho_texto("Grande")
    assert janela.ribbon.height() == altura_ribbon() and TIPOGRAFIA.tamanho_base_pt == 11
