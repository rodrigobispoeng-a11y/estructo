"""Pedidos de 20/12/2026: «Só cotas e textos» num clique e o menu do filtro de seleção que não fecha a cada marcação,
com «Marcar todos» e «Desmarcar todos»."""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt

from tests.test_cortes_edicao import _janela


def _acao(menu, texto):
    return next(a for a in menu.actions() if a.text() == texto)


def test_so_cotas_e_textos_seleciona_so_anotacoes(qtbot):
    janela, planta, _ed, _tipo = _janela(qtbot)
    janela.registro.executar("editar.filtro_cotas")
    assert janela.filtro_selecao == {"Cotas e textos"}
    assert janela.tipos_do_filtro() == frozenset({"DesenhoPlanta"})
    assert planta.filtro_tipos == frozenset({"DesenhoPlanta"})
    assert janela.ribbon.botoes["editar.filtro_cotas"].isChecked()
    assert "cotas e textos" in janela.rotulo_filtro.text()


def test_menu_do_filtro_fica_aberto_ao_marcar_e_desmarcar(qtbot):
    from estructo_ui.janela_principal import TIPOS_SELECIONAVEIS
    janela, *_ = _janela(qtbot)
    menu = janela.menu_filtro
    menu.popup(QPoint(200, 200))
    qtbot.waitUntil(menu.isVisible)
    for texto in ("Vigas", "Lajes", "Cargas"):                 # desmarcar vários seguidos, sem reabrir
        qtbot.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(_acao(menu, texto)).center())
        assert menu.isVisible()
    assert janela.filtro_selecao == {"Pilares", "Fundações", "Cotas e textos"}
    qtbot.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(_acao(menu, "Desmarcar todos")).center())
    assert menu.isVisible() and janela.filtro_selecao == set()
    assert not any(_acao(menu, t).isChecked() for t in TIPOS_SELECIONAVEIS)
    qtbot.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(_acao(menu, "Marcar todos")).center())
    assert menu.isVisible() and janela.filtro_selecao == set(TIPOS_SELECIONAVEIS)
    menu.setActiveAction(_acao(menu, "Pilares"))               # pelo teclado também
    qtbot.keyClick(menu, Qt.Key.Key_Space)
    assert menu.isVisible() and "Pilares" not in janela.filtro_selecao
    qtbot.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(_acao(menu, "Só vigas")).center())
    qtbot.waitUntil(lambda: not menu.isVisible())             # escolha única: fecha como antes
    assert janela.filtro_selecao == {"Vigas"}
