"""Ortogonal e snaps no editor de armaduras iguais aos do modelador (pedido do Eng. Rodrigo, 23/11/2026)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from estructo_ui.capturas_comuns import CAPTURAS_NA_BARRA, CAPTURAS_PADRAO
from tests.test_editor_documento_p3h import _doc, _janela


def test_barra_de_capturas_como_a_do_modelador(qtbot):
    j = _janela(qtbot, _doc())
    assert list(j.botoes_captura) == list(CAPTURAS_NA_BARRA)
    assert j.snaps_do_editor() == set(CAPTURAS_PADRAO)               # sem a janela principal: os de fábrica
    assert j.vista.snaps_ligados == set(CAPTURAS_PADRAO)
    j.capturas["Ponto médio"].setChecked(True)
    assert "Ponto médio" in j.vista.snaps_ligados


def test_ortogonal_trava_e_f8_alterna(qtbot):
    j = _janela(qtbot, _doc())
    assert "Ortogonal" not in j.vista.snaps_ligados
    qtbot.keyClick(j.vista, Qt.Key.Key_F8)
    assert "Ortogonal" in j.vista.snaps_ligados and j.capturas["Ortogonal"].isChecked()
    # oráculo à mão: base (0; 0), cursor (1,0; 0,1) com o Ortogonal → (1,0; 0,0), na horizontal
    ponto, _snap = j.vista.capturar((1.0, 0.1), j.vista.referencias_perto((1.0, 0.1)), base=(0.0, 0.0))
    assert ponto == pytest.approx((1.0, 0.0))
    qtbot.keyClick(j.vista, Qt.Key.Key_F10)
    assert "Ortogonal" not in j.vista.snaps_ligados and not j.capturas["Ortogonal"].isChecked()


def test_mesmo_estado_da_janela_principal(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janela_principal import JanelaPrincipal
    principal = JanelaPrincipal()
    qtbot.addWidget(principal)
    principal.definir_capturas({"Extremidade", "Perpendicular"})
    j = JanelaDocumentoProjeto(_doc(), principal)
    qtbot.addWidget(j)
    assert j.snaps_do_editor() == {"Extremidade", "Perpendicular"}
    j.capturas["Ortogonal"].setChecked(True)
    assert principal.capturas["Ortogonal"].isChecked()              # uma barra de estado só
