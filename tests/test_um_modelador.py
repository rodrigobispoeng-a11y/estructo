"""Pedido de 10/11/2026 00h18: um só modelador por edifício (abrir outro pavimento troca a planta nele) e o seletor de
pavimento sempre à vista na barra da planta, ligado ao do topo."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox

from tests.test_cortes_edicao import _janela


def test_abrir_outro_pavimento_usa_o_mesmo_modelador(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    n = janela.abas_centrais.count()
    outro = next(p for p in ed.pavimentos if p.id != tipo.id)
    janela.abrir_modelador(("pavimento", ed.id, outro.id))
    assert janela.abas_centrais.count() == n
    editor = janela.abas_centrais.currentWidget()
    planta = editor.plantas["Planta"]
    assert planta.pavimento_ativo == outro.id
    assert "›" not in janela.abas_centrais.tabText(janela.abas_centrais.currentIndex())
    combo = editor.findChild(QComboBox, "pavimentoModelador")
    assert combo is not None and combo.currentData() == outro.id
    combo.setCurrentIndex(combo.findData(tipo.id))
    combo.activated.emit(combo.currentIndex())                       # escolha do usuário na barra
    assert janela.barra_topo.pavimento.currentData() == tipo.id and planta.pavimento_ativo == tipo.id
    janela.mudar_pavimento(+1)                                       # Pavimento abaixo: a barra acompanha
    assert combo.currentIndex() == janela.barra_topo.pavimento.currentIndex()
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
