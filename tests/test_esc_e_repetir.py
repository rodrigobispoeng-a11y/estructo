"""Esc e repetir comando (pedidos do Eng. Rodrigo de 22/11/2026 20h25 Cuiabá, D-511).

Oráculo: o próprio pedido. «Depois de usar um comando e concluir, o botão direito ou o Enter repete esse último comando,
inclusive reabre janelas de diálogo, se essa foi a última ação»; «o Esc cancela, inclusive fecha janelas de diálogo».
"""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.teclas_globais import repetivel


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_o_que_repete():
    assert repetivel("ferramentas.limpar_edificio") and repetivel("analise.processar") and repetivel("ver.distancia")
    assert not any(repetivel(c) for c in ("etapa.3", "projeto.abrir", "editar.desfazer", "ver.tema", "janela.paineis",
                                          "ver.area_maxima", ""))


def test_comando_que_abre_janela_vira_o_ultimo_e_repete(janela):
    chamadas = []
    janela.registro.definir_acao("ferramentas.limpar_edificio", lambda: chamadas.append(1))
    janela.registro.executar("ferramentas.limpar_edificio")
    assert janela._ultimo_comando == "ferramentas.limpar_edificio"
    janela.registro.executar("etapa.3")                       # trocar de etapa não substitui o último
    assert janela._ultimo_comando == "ferramentas.limpar_edificio"
    assert janela._repetir_comando() and chamadas == [1, 1]


def test_esc_fecha_a_janela_solta(janela, qtbot):
    solta = QWidget(janela, Qt.WindowType.Window)
    qtbot.addWidget(solta)
    solta.show()
    solta.activateWindow()
    qtbot.keyClick(solta, Qt.Key.Key_Escape)
    assert not solta.isVisible()
    assert janela.isVisible()                                 # a principal nunca fecha pelo Esc
    qtbot.keyClick(janela, Qt.Key.Key_Escape)
    assert janela.isVisible()
