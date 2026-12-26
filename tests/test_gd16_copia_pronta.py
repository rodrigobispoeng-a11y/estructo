"""GD.16 (14/12/2026): a cópia pronta do molde (abrir a folha sem contar de novo a caixa de cada traço).

- `Molde.aprontar` faz a mesma cópia de `Molde.grupo` (mesmos itens, ordem, geometria, caneta, pincel, transformação
  e caixa), com a caixa de cada item já contada; `grupo` entrega essa cópia uma vez e avisa para fazer outra.
- `preparar_molde` (linha de fundo) deixa o molde com a cópia pronta.
- `preparo_folhas.refazer_pronto` refaz a cópia levada, só de molde que ainda está na memória.
"""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from tests.test_gd13_abrir_folha import _assinatura, _itens  # noqa: E402


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_copia_pronta_igual_a_copia_da_aba(monkeypatch):
    _app()
    from estructo_ui.folha import desenho_vista as dv
    avisos = []
    monkeypatch.setattr(dv, "_AO_LEVAR_PRONTO", avisos.append)
    molde = dv.Molde(_itens())
    esperado = molde._copias()
    assert molde.aprontar() is True and molde.tem_pronto()
    assert molde.aprontar() is False                  # uma cópia pronta por vez
    pronto = molde._prontos[0]
    g1 = molde.grupo()
    assert g1 is pronto and not molde.tem_pronto() and avisos == [molde]
    g2 = molde.grupo()                                # sem a pronta: copia na hora, como antes (e avisa de novo)
    assert g2 is not g1 and avisos == [molde, molde]
    for g in (g1, g2):
        assert g.boundingRect() == esperado.boundingRect()
        assert [_assinatura(x) for x in g.childItems()] == [_assinatura(x) for x in esperado.childItems()]
        assert all(x.parentItem() is g for x in g.childItems())


def test_aprontar_cede_a_vez():
    _app()
    from estructo_ui.folha import desenho_vista as dv
    vezes = []
    molde = dv.Molde(_itens())
    molde.aprontar(lambda: vezes.append(1))
    assert len(vezes) >= 2 * (300 // dv.ITENS_POR_CEDER_COPIA)


def test_refazer_pronto_so_de_molde_guardado(monkeypatch):
    _app()
    from estructo_ui.folha import desenho_vista as dv
    from estructo_ui.folha import preparo_folhas as pf
    monkeypatch.setattr(pf, "CALMA_PRONTO_S", 0.0)
    monkeypatch.setattr(dv, "_MOLDES", {})
    monkeypatch.setattr(dv, "_MOLDES_FIXOS", {})
    monkeypatch.setattr(dv, "_peso_guardado", 0)
    guardado, solto = dv.Molde(_itens()), dv.Molde(_itens())
    dv._guardar(("chave",), guardado)
    pf.refazer_pronto(guardado)
    pf.refazer_pronto(solto)
    pf.esperar_prontos(30)
    assert guardado.tem_pronto()
    assert not solto.tem_pronto()                      # saiu da memória: nada de cópia


def test_preparo_liga_o_aviso():
    _app()
    from estructo_ui.folha import desenho_vista as dv
    from estructo_ui.folha import preparo_folhas as pf
    antes = dv._AO_LEVAR_PRONTO
    try:
        pf.PreparoDasFolhas()
        assert dv._AO_LEVAR_PRONTO is (pf.refazer_pronto if pf.LIGADO else antes)
    finally:
        dv._AO_LEVAR_PRONTO = antes


def test_copia_com_itens_do_qt_desenha_igual():
    """GD.17 (15/12/2026): a cópia pronta é feita com itens criados pelo próprio Qt (sem o embrulho do Python que o Qt
    consulta a cada pintura) e a linha vira o caminho do segmento; a cópia na hora (linha da tela), com as classes do
    Python. As duas com a mesma imagem, pixel a pixel, do grupo de antes."""
    _app()
    from PySide6.QtWidgets import QGraphicsItemGroup, QGraphicsLineItem
    from estructo_ui.folha import desenho_vista as dv
    from tests.test_em6_blocos_uma_vez import _imagem
    itens = _itens()
    antes = QGraphicsItemGroup()
    for i in itens:
        antes.addToGroup(dv._clone(i))
    molde = dv.Molde(itens)
    molde.aprontar()
    pronta, na_hora = molde.grupo(), molde.grupo()
    for g in (pronta, na_hora):
        assert not any(isinstance(i, QGraphicsLineItem) for i in g.childItems())
        assert _imagem(g) == _imagem(antes)
