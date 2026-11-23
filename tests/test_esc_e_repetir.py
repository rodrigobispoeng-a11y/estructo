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


def test_calculadora_em_verificacao_pergunta_antes_de_sair(janela, qtbot, monkeypatch):
    """Pedido de 22/11/2026 20h35: com um elemento em verificação na calculadora, o Esc pergunta se quer sair sem
    salvar; sem mexer em nada, fecha direto."""
    from PySide6.QtWidgets import QMessageBox
    calc = janela.abrir_calculadora_bloco()
    calc = calc or janela._calculadora_bloco
    qtbot.addWidget(calc)
    perguntas = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: perguntas.append(a) or QMessageBox.StandardButton.No)
    from PySide6.QtWidgets import QAbstractSpinBox
    campo = next(c for c in calc.findChildren(QAbstractSpinBox) if c.isVisible() and c.isEnabled())
    qtbot.keyClick(campo, Qt.Key.Key_Up)                      # o usuário mexeu num dado: em verificação
    assert calc.em_verificacao
    qtbot.keyClick(campo, Qt.Key.Key_Escape)
    assert len(perguntas) == 1 and calc.isVisible()           # «Não»: continua na calculadora
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    qtbot.keyClick(campo, Qt.Key.Key_Escape)
    assert not calc.isVisible()


def test_calculadora_sem_mexer_fecha_direto(janela, qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    janela.abrir_calculadora_viga()
    calc = janela._calculadora_viga
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: pytest.fail("não devia perguntar"))
    qtbot.keyClick(calc, Qt.Key.Key_Escape)
    assert not calc.isVisible()
