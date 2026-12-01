"""Diálogos do IFC das disciplinas (01/12/2026, Eng. Rodrigo: «o botão não habilita o clique»): a barra Aplicar/Cancelar
sem campos acompanhados nascia com o botão principal desligado («Nada alterado»), e o «Carregar» do IFC e o «OK» do
estilo nunca respondiam. Os testes da tela trocavam o diálogo por uma função, por isso não pegaram. Oráculo: o botão
principal nasce habilitado e o clique aceita o diálogo."""
from __future__ import annotations


def test_carregar_ifc_habilitado_e_aceita(qtbot):
    from PySide6.QtWidgets import QDialog, QPushButton

    from estructo_ui.vista3d.painel_ifc import DialogoDisciplinaIFC
    d = DialogoDisciplinaIFC("E26027-CLINICA-VATS_0.IFC")
    qtbot.addWidget(d)
    botao = next(b for b in d.findChildren(QPushButton) if b.text() == "Carregar")
    assert botao.isEnabled()
    botao.click()
    assert d.result() == QDialog.DialogCode.Accepted
    assert d.disciplina.currentData() == "EST × ARQ"


def test_ok_do_estilo_do_ifc_habilitado_e_aceita(qtbot):
    from PySide6.QtWidgets import QDialog, QPushButton

    from estructo.modelo.modelos_ifc import ModeloIFC
    from estructo_ui.vista3d.painel_ifc import DialogoEstiloIFC
    d = DialogoEstiloIFC(ModeloIFC(id="a", nome="ARQ", caminho="arq.ifc", disciplina="EST × ARQ"))
    qtbot.addWidget(d)
    botao = next(b for b in d.findChildren(QPushButton) if b.text() == "OK")
    assert botao.isEnabled()
    botao.click()
    assert d.result() == QDialog.DialogCode.Accepted
