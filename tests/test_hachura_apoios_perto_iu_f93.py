"""IU.F93 (14/12/2026, «Cortar os tempos do modelador»): a hachura da laje com desnível (e a da rampa) é recortada só
pelas faces das vigas e dos pilares perto dela, e a laje fica na cena no redesenho por partes se esses apoios saem
iguais (antes toda laje com hachura era refeita a cada apoio mexido em qualquer lugar da planta).

Oráculos: (1) a planta desenhada inteira (retrato do MS.2) e o caminho de cada hachura igual ao dela; (2) a hachura
recortada pela união de todas as faces da planta (a conta de antes) dá o mesmo caminho no edifício-modelo.
"""
from __future__ import annotations

from tests.test_planta_por_partes_ms2 import _desenhada_inteira, _retrato, obra  # noqa: F401


def _hachuras(vista) -> list:
    from PySide6.QtCore import Qt
    return [i for i in vista.cena.items(Qt.SortOrder.AscendingOrder) if i.data(1) in ("hachura_clara", "rampa")]


def test_laje_com_hachura_fica_quando_os_apoios_perto_nao_mudam(qtbot, obra):  # noqa: F811
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPainterPath
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    from estructo_ui.planta.comum import _aneis
    ed = obra.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    h = cm.Historico(obra)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.carregar(ed, pav.id)
    laje = next(f for f in vista.figuras if f.tipo == "Laje" and f.camada == "ativo" and f.hachura_clara)
    antes = _hachuras(vista)
    assert antes

    # oráculo 2: recortar pela união de todas as faces dá o mesmo caminho
    todas = QPainterPath()
    todas.setFillRule(Qt.FillRule.WindingFill)
    for f in vista.figuras:
        if f.camada == "ativo" and f.tipo in ("Viga", "Pilar") and f.contornos:
            todas.addPath(_aneis(f))
    assert _aneis(laje).subtracted(todas.simplified()) == antes[0].path()

    caixa = _aneis(laje).boundingRect().adjusted(-1.0, -1.0, 1.0, 1.0)
    longe = [p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras)
             and not caixa.contains(p.x, p.y)]
    perto = [p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras)
             and caixa.contains(p.x, p.y)]
    assert longe and perto

    def igual(passo):
        inteira = _desenhada_inteira(vista)
        qtbot.addWidget(inteira)
        assert _retrato(vista) == _retrato(inteira), passo
        assert [i.path() for i in _hachuras(vista)] == [i.path() for i in _hachuras(inteira)], passo

    vista.aplicar(h.executar(cm.mover(ed, [longe[0].id], 0.05, 0.0)))
    assert vista._partes is not None
    assert {id(i) for i in _hachuras(vista)} == {id(i) for i in antes}      # a laje longe do pilar ficou
    igual("pilar longe")
    vista.aplicar(h.executar(cm.mover(ed, [perto[0].id], 0.05, 0.0)))
    igual("pilar perto")
    vista.aplicar(h.desfazer())
    igual("desfazer")
    vista.aplicar(h.desfazer())
    igual("desfazer de novo")
