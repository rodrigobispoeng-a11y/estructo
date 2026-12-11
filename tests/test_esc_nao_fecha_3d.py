"""Esc no visualizador 3D (Eng. Rodrigo, 11/12/2026): «dentro do visualizador 3D, clicar em Esc não fecha o 3D. Fechar
deve ser a partir da janela». Oráculo: o próprio pedido, com a regra de 22/11 (um Esc cancela o que está em curso e volta
ao Selecionar). Vale para toda janela 3D (modelo, ferros em 3D, que é a mesma janela única do #890); a janela solta que
não é 3D continua fechando pelo Esc (test_esc_e_repetir)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from estructo.cena3d import peca_de
from estructo_ui.janela_principal import JanelaPrincipal


@pytest.fixture
def principal(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _esc(qtbot, janela):
    janela.activateWindow()
    qtbot.keyClick(janela.vista, Qt.Key.Key_Escape)


def test_esc_nao_fecha_a_janela_3d_do_modelo_e_solta_a_selecao(principal, qtbot):
    from estructo.modelo import arquivo
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = principal.abrir_vista3d_em_janela(projeto.edificios[0])
    j.show()
    alguns = sorted({peca_de(p) for p in j.vista.cena.mostrados()})[:2]
    j.vista.selecionar(alguns)
    assert j.vista.cena.selecao
    _esc(qtbot, j)
    assert j.isVisible()                                  # o Esc não fecha
    assert not j.vista.cena.selecao                       # solta a seleção (volta ao Selecionar)
    _esc(qtbot, j)
    assert j.isVisible()                                  # sem nada em curso, continua aberta
    j.close()                                             # fechar só pela janela


def test_esc_nao_fecha_os_ferros_em_3d(principal, qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from tests.test_pilar_desenho import _doc
    ed = JanelaDocumentoProjeto(_doc()[2])
    qtbot.addWidget(ed)
    j = ed.abrir_3d()
    qtbot.addWidget(j)
    j.show()
    _esc(qtbot, j)
    assert j.isVisible()
