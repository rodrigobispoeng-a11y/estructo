"""Editor da folha (pedido do Eng. Rodrigo, 04/12/2026: «adicione caixa de seleção no editor de planta de emissão» e
«a interface do Estructo deve ser extremamente fluida»).

- Caixa de seleção como no CAD: da esquerda para a direita (janela) pega só o desenho inteiro dentro; da direita para
  a esquerda (cruzamento) pega o que a caixa toca. Shift soma. Clique no vazio limpa.
- Várias selecionadas: arrastar move todas e Delete tira todas, cada um numa ação só do desfazer.
- Selecionar não refaz a folha (antes cada clique convertia de novo o desenho dos documentos para o Qt).

Posições à mão (mm de papel): S1 com a caixa 40 × 20 em (100, 300); S2 em (300, 300).
"""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF

from estructo.desenho import folha as fl
from tests.test_folha_p7a import _doc
from tests.test_folha_p7c import aba  # noqa: F401 (fixture)


def _duas(aba):
    s2 = _doc("S2")
    aba.hist.executar(fl.documento_no_projeto(aba.ed, s2))
    for doc, pos in ((aba.s1, (100.0, 300.0)), (s2, (300.0, 300.0))):
        aba.vista.executar(fl.inserir_vista(aba.ed, aba.vista.folha_id, doc.id, posicao=pos))
    aba.vista.redesenhar()
    vistas = aba.vista.vistas()
    caixas = {v.id: fl.caixa_no_papel(v, next(d for d in aba.ed.documentos if d.id == v.documento_id))
              for v in vistas}
    return vistas[0].id, vistas[1].id, caixas


def _caixa(vista, a, b, somar=False):
    vista.pressionar(QPointF(*a), QPointF(0, 0), somar=somar)
    assert vista.na_caixa()
    vista.esticar_caixa(QPointF(*b))
    vista.soltar(QPointF(*b))
    assert not vista.na_caixa()


def test_janela_e_cruzamento(aba):
    v1, v2, c = _duas(aba)
    vista = aba.vista
    y0, y1 = c[v1][1] - 5, c[v1][3] + 5
    # janela da esquerda para a direita que cobre S1 inteira e só metade de S2: só S1
    meio_s2 = (c[v2][0] + c[v2][2]) / 2
    _caixa(vista, (c[v1][0] - 5, y0), (meio_s2, y1))
    assert vista.selecionadas == [v1] and vista.selecionada == v1
    # cruzamento (da direita para a esquerda) do mesmo tamanho: pega as duas
    _caixa(vista, (meio_s2, y1), (c[v1][0] - 5, y0))
    assert set(vista.selecionadas) == {v1, v2}
    # clique no vazio limpa
    _caixa(vista, (5.0, 5.0), (5.0, 5.0))
    assert vista.selecionadas == [] and vista.selecionada == ""
    # Shift soma
    _caixa(vista, (c[v2][0] - 2, c[v2][1] - 2), (c[v2][2] + 2, c[v2][3] + 2))
    _caixa(vista, (c[v1][0] - 2, c[v1][1] - 2), (c[v1][2] + 2, c[v1][3] + 2), somar=True)
    assert set(vista.selecionadas) == {v1, v2}


def test_mover_e_apagar_varias_numa_acao(aba):
    v1, v2, c = _duas(aba)
    vista = aba.vista
    vista.selecionar_vistas([v1, v2])
    antes = {v.id: tuple(v.posicao) for v in vista.vistas()}
    assert vista.mover_varias([v1, v2], 10.0, -5.0)
    depois = {v.id: tuple(v.posicao) for v in vista.vistas()}
    for i in (v1, v2):
        assert depois[i] == pytest.approx((antes[i][0] + 10.0, antes[i][1] - 5.0))
    aba.hist.desfazer()                                   # um Ctrl+Z volta as duas
    assert {v.id: tuple(v.posicao) for v in vista.vistas()} == antes
    vista.redesenhar()
    vista.selecionar_vistas([v1, v2])
    assert vista.apagar_selecionada() and vista.vistas() == []
    aba.hist.desfazer()
    assert {v.id for v in vista.vistas()} == {v1, v2}


def test_selecionar_nao_refaz_a_folha(aba, monkeypatch):
    v1, v2, _c = _duas(aba)
    vista = aba.vista
    from estructo_ui.folha import desenho_vista as dv
    chamadas = []
    original = dv.grupo_do_documento
    monkeypatch.setattr(dv, "grupo_do_documento", lambda *a, **k: chamadas.append(1) or original(*a, **k))
    vista.selecionar_vista(v1)
    vista.selecionar_vista(v2)
    vista.selecionar_vistas([v1, v2])
    assert chamadas == []
    vista.redesenhar()                                    # refazer a folha reaproveita os desenhos convertidos
    assert chamadas == []
