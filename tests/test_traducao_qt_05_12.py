"""05/12/2026: a caixa de fechar com alterações não salvas mostrava «Save / Discard / Cancel». Com a tradução do Qt
instalada (como o app.py faz), os botões padrão saem em português."""
from __future__ import annotations

from PySide6.QtWidgets import QApplication, QMessageBox

from estructo_ui import traducao_qt

B = QMessageBox.StandardButton


def test_botoes_padrao_em_portugues(qtbot):
    app = QApplication.instance()
    assert traducao_qt.instalar(app)
    try:
        caixa = QMessageBox()
        qtbot.addWidget(caixa)
        caixa.setStandardButtons(B.Save | B.Discard | B.Cancel | B.Yes | B.No | B.Close)
        textos = {caixa.button(b).text().replace("&", "") for b in (B.Save, B.Discard, B.Cancel, B.Yes, B.No, B.Close)}
        assert textos == {"Salvar", "Descartar", "Cancelar", "Sim", "Não", "Fechar"}
    finally:
        for t in traducao_qt._instaladas:
            app.removeTranslator(t)
        traducao_qt._instaladas.clear()
