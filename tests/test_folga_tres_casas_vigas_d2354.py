"""D-2354 (Eng. Rodrigo, 16/12/2026): nas vigas, a folga de cada linha de esforço e reação é |E(3 casas) − E|, a mesma
linha numa rodada do Estructo com as cargas da grelha em 3 casas em tf/m, como o TQS grava o .GRE.

Oráculo (cálculo manual, obra-padrão Piso 2 V4 vão 1, «Mk mín: maior diferença nos 13 pontos»):
- T −0,37, E −0,68, E(3 casas) −0,40 kN·m → folga |−0,40 − (−0,68)| = 0,28.
- limite do julgamento ±0,20 (texto do critério): |E − T| = 0,31 > 0,20 → fora; com a folga 0,31 ≤ 0,48 → dentro.
- placar: piso 0 → (0,31 − 0,28) / 0,37 = 8,1 % (sem a folga: 0,31 / 0,37 = 83,8 %).
- linha de flexão (grupo fora de Esforços e Reações) não ganha folga.
"""
from __future__ import annotations

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.tqs import placar as pl


def _comp(e_mk: float, e_as: float) -> cv.ComparacaoViga:
    c = cv.ComparacaoViga("Piso 2 · V4")
    c.linhas = [cv.Linha("V4", 1, "Esforços", "Mk mín: maior diferença nos 13 pontos", "kN·m", -0.37, e_mk,
                         situacao=cv.FORA, criterio="TOLERÂNCIAS v1 item 8 (ponto 8/12) · limite ±0,20"),
                cv.Linha("V4", 1, "Flexão", "As vão", "cm²", 2.00, e_as, situacao=cv.OK, criterio="item 13")]
    return c


def test_folga_e_julgamento():
    base, var = [_comp(-0.68, 2.10)], [_comp(-0.40, 2.30)]
    n = cv.com_folga_da_variante(base, var, "do .GRE com 3 casas")
    assert n == 1
    mk, aco = base[0].linhas
    assert mk.folga == pytest.approx(0.28)
    assert mk.situacao == cv.OK
    assert "folga do .GRE com 3 casas 0,28 (D-2354)" in mk.criterio
    assert aco.folga == 0.0 and aco.estructo == 2.10


def test_placar_desconta_a_folga_da_variante():
    base = [_comp(-0.68, 2.10)]
    cv.com_folga_da_variante(base, [_comp(-0.40, 2.30)], "do .GRE com 3 casas")
    mk = base[0].linhas[0]
    assert pl.diferenca_relativa(mk.estructo, mk.tqs, 0.0, mk.folga) == pytest.approx(0.03 / 0.37)
    assert pl.diferenca_relativa(mk.estructo, mk.tqs, 0.0) == pytest.approx(0.31 / 0.37)


def test_sem_par_na_variante_fica_igual():
    base = [_comp(-0.68, 2.10)]
    outra = cv.ComparacaoViga("Piso 2 · V5")
    outra.linhas = list(_comp(-0.40, 2.30).linhas)
    assert cv.com_folga_da_variante(base, [outra], "x") == 0
    assert base[0].linhas[0].folga == 0.0 and base[0].linhas[0].situacao == cv.FORA


def test_maior_diferenca_lida_no_mesmo_ponto():
    """O ponto pior da base é o 8; na variante o ponto pior é outro, mas a folga é lida no ponto 8 da série:
    E(base) −0,68, E(3 casas, ponto 8) −0,45 → folga 0,23 (a linha da variante, de outro ponto, não serve)."""
    base, var = [_comp(-0.68, 2.10)], [_comp(-9.0, 2.30)]
    serie = cv.SerieVao(1, tuple(i / 12 for i in range(13)), (0.0,) * 13, (0.0,) * 13, (0.0,) * 13, (0.0,) * 13)
    serie.m_min_est = tuple(-0.45 if i == 8 else -1.0 for i in range(13))
    serie.m_max_est = (0.0,) * 13
    var[0].series = [serie]
    cv.com_folga_da_variante(base, var, "x")
    assert base[0].linhas[0].folga == pytest.approx(0.23)
