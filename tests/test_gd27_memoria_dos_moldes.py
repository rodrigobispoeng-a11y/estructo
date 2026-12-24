"""GD.27 (24/12/2026): o molde do desenho da folha guarda só o que as cópias usam (a receita), com uma caneta e um pincel para
todos os traços iguais, e o carimbo e a tarja ficam com duas cópias prontas. Oráculo: os itens de antes, copiados um a um
(`_clone`)."""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from tests.test_gd13_abrir_folha import _assinatura, _itens  # noqa: E402


def test_solta_os_itens_e_a_copia_e_a_mesma(qapp):
    from PySide6.QtGui import QPainterPath, QPen, QColor
    from PySide6.QtWidgets import QGraphicsPathItem
    from estructo_ui.folha import desenho_vista as dv
    itens = _itens()
    # canetas que só diferem no que a chave não separa: a ponta do traço e o padrão
    for ponta, padrao in ((dv.Qt.PenCapStyle.RoundCap, [2.0, 3.0]), (dv.Qt.PenCapStyle.FlatCap, [2.0, 3.0]),
                          (dv.Qt.PenCapStyle.FlatCap, [5.0, 1.0])):
        caneta = QPen(QColor("#102030"), 0.4)
        caneta.setCapStyle(ponta)
        caneta.setDashPattern(padrao)
        caminho = QPainterPath()
        caminho.addRect(0, 0, 10, 5)
        item = QGraphicsPathItem(caminho)
        item.setPen(caneta)
        itens.append(item)
    molde = dv.Molde(list(itens))
    esperadas = [dv._clone(i) for i in itens]
    grupo = molde.grupo()
    assert molde.itens == () and not molde.vazio
    outro = molde.grupo()                               # sem os itens, a receita basta
    for g in (grupo, outro):
        filhos = g.childItems()
        assert len(filhos) == len(itens)
        assert [f.pen() for f in filhos if hasattr(f, "pen")] == [e.pen() for e in esperadas if hasattr(e, "pen")]
        assert [f.brush() for f in filhos[-3:]] == [e.brush() for e in esperadas[-3:]]
    assert [_assinatura(x) for x in grupo.childItems()] == [_assinatura(x) for x in outro.childItems()]
    canetas = [r[3] for r in molde._receita if r[3] is not None]
    assert len({id(c) for c in canetas}) < len(canetas)
    assert all(a is b for a in canetas for b in canetas if a == b)


def test_molde_vazio(qapp):
    from estructo_ui.folha import desenho_vista as dv
    molde = dv.Molde([])
    assert molde.vazio and molde.grupo() is None and molde.aprontar() is False


def test_reserva_de_duas_copias(qapp):
    from estructo_ui.folha import desenho_vista as dv
    molde = dv.Molde(_itens())
    molde.reserva = 2
    assert molde.aprontar() and molde.aprontar() and not molde.aprontar()
    a, b = molde.grupo(), molde.grupo()
    assert a is not b and not molde.tem_pronto()
    assert [_assinatura(x) for x in a.childItems()] == [_assinatura(x) for x in b.childItems()]
