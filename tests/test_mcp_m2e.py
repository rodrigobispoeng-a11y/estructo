"""M.2e: a IA lança pilar em L, U, T e circular, como o lançamento da tela (20/11/2026).

Oráculo à mão: a caixa envolvente de cada forma pelas abas (comprimento × espessura, cm → m):
- L com abas [[60, 20], [50, 15]]: b = 0,60 e h = 0,50 (a 1ª aba em x, a 2ª em y);
- U com abas [[80, 20], [40, 20], [40, 20]]: b = 0,80 e h = máx(0,40; 0,40) = 0,40;
- circular com b = 50: diâmetro 0,50 e h = b.
"""
from __future__ import annotations

import pytest

from estructo.mcp import sessao as ss
from tests.test_mcp_m2c import _executar, exe  # noqa: F401 (fixture)


def _novo(e, nome):
    return next(p for p in e.pilares if p.nome == nome)


def test_formas_com_abas_e_circular(exe):  # noqa: F811
    _proj, e, _tipo, sessao, h = exe
    _executar(sessao, "criar_pilar", {"x": 10.0, "y": 5.0, "forma": "Em L", "abas": [[60, 20], [50, 15]],
                                      "nome": "P30"})
    pl = _novo(e, "P30")
    assert pl.forma == "Em L" and all([v for aba in lc.abas for v in aba] == pytest.approx([0.60, 0.20, 0.50, 0.15])
                                      for lc in pl.lances)
    assert all((lc.b, lc.h) == pytest.approx((0.60, 0.50)) for lc in pl.lances)
    _executar(sessao, "criar_pilar", {"x": 14.0, "y": 5.0, "forma": "Em U",
                                      "abas": [[80, 20], [40, 20], [40, 20]], "nome": "P31"})
    assert all((lc.b, lc.h) == pytest.approx((0.80, 0.40)) for lc in _novo(e, "P31").lances)
    _executar(sessao, "criar_pilar", {"x": 18.0, "y": 5.0, "forma": "Circular", "b": 50.0, "h": 99.0,
                                      "nome": "P32"})
    pc = _novo(e, "P32")
    assert pc.forma == "Circular" and all((lc.b, lc.h) == pytest.approx((0.50, 0.50)) for lc in pc.lances)
    _executar(sessao, "criar_pilar", {"x": 22.0, "y": 5.0, "forma": "Em T", "b": 60.0, "h": 50.0, "nome": "P33"})
    pt = _novo(e, "P33")                                  # sem abas: as do painel (mesa 60 × 20, alma 50 × 20)
    assert pt.forma == "Em T" and [v for aba in pt.lances[0].abas for v in aba] == pytest.approx(
        [0.60, 0.20, 0.50, 0.20])
    h.desfazer()
    assert "P33" not in [p.nome for p in e.pilares]


def test_recusas(exe):  # noqa: F811
    _proj, e, _tipo, sessao, _h = exe
    for params, motivo in (({"forma": "Oval"}, "forma deve ser"),
                           ({"forma": "Retangular", "abas": [[60, 20], [50, 20]]}, "só nas formas"),
                           ({"forma": "Em L", "abas": [[60, 20]]}, "precisa de 2 abas"),
                           ({"forma": "Em L", "abas": [[60, 60], [50, 20]]}, "menor que o comprimento")):
        r = _executar(sessao, "criar_pilar", {"x": 1.0, "y": 1.0, **params})
        assert r["resultado"] == ss.RECUSADA_VALIDACAO and motivo in r["motivo"], (params, r)
    assert [p.nome for p in e.pilares] == ["P1", "P2"]
