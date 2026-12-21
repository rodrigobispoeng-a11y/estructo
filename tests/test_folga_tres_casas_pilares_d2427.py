"""D-2427 (VI.11c2s): a folga do .GRE com 3 casas da D-2354 vale também para os esforços dos lances de pilar
(«Pórtico (VTN)» e «Pilares»), linha a linha, com o limite no texto «item 8 (±x kN·m)».

Oráculo (cálculo manual, geometria especial, P6 lance 4, Variável do eixo menor no pórtico VTN):
- T 0,74, E 0,83, E(3 casas) 0,75 kN·m → folga |0,75 − 0,83| = 0,08;
- limite do julgamento ±0,05 (texto do critério): |E − T| = 0,09 > 0,05 → fora; com a folga 0,09 ≤ 0,13 → dentro;
- placar: (0,09 − 0,08) / 0,74 = 1,35 % (sem a folga 0,09 / 0,74 = 12,2 %);
- a linha do grupo de geometria do pilar não ganha folga.
"""
from __future__ import annotations

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.tqs import placar as pl

GRUPO = "Esforços verticais (VTN)"


def _comp(e_m: float, e_b: float) -> cv.ComparacaoViga:
    c = cv.ComparacaoViga("P6")
    c.linhas = [cv.Linha("P6", 4, GRUPO, "|M| menor das pontas (kN·m)", "kN·m", 0.74, e_m, situacao=cv.FORA,
                         criterio="item 8 (±0,05)"),
                cv.Linha("P6", 4, "Geometria", "b (cm)", "cm", 30.0, e_b, situacao=cv.OK, criterio="item 1")]
    return c


def test_folga_e_julgamento_no_formato_dos_pilares():
    base = [_comp(0.83, 30.0)]
    assert cv.com_folga_da_variante(base, [_comp(0.75, 31.0)], "do .GRE com 3 casas", (GRUPO,)) == 1
    m, b = base[0].linhas
    assert m.folga == pytest.approx(0.08)
    assert m.situacao == cv.OK
    assert "folga do .GRE com 3 casas 0,08 (D-2354)" in m.criterio
    assert b.folga == 0.0 and b.estructo == 30.0


def test_placar_desconta_a_folga():
    base = [_comp(0.83, 30.0)]
    cv.com_folga_da_variante(base, [_comp(0.75, 30.0)], "do .GRE com 3 casas", (GRUPO,))
    m = base[0].linhas[0]
    assert pl.diferenca_relativa(m.estructo, m.tqs, 0.0, m.folga) == pytest.approx(0.01 / 0.74)
    assert pl.diferenca_relativa(m.estructo, m.tqs, 0.0) == pytest.approx(0.09 / 0.74)


def test_folga_que_nao_basta_fica_fora():
    """E(3 casas) 0,81: folga 0,02; |E − T| = 0,09 > 0,05 + 0,02 → segue fora."""
    base = [_comp(0.83, 30.0)]
    cv.com_folga_da_variante(base, [_comp(0.81, 30.0)], "do .GRE com 3 casas", (GRUPO,))
    assert base[0].linhas[0].situacao == cv.FORA
