"""CT.8: contas do roteiro `tools/bench/esforcos_linha_grelha_tqs.py`, à mão."""
from __future__ import annotations

import pytest

from tools.bench.esforcos_linha_grelha_tqs import linhas, maximos


def test_tiras_vizinhas_somam_e_o_cortante_so_conta_a_partir_de_d():
    """Duas tiras juntas (y 1,00 e 1,04): M linear de 0 a 4 e de 0 a 2 em 2 m → 6 na
    ponta; V = 2 + 1 = 3 (a 2ª barra corre ao contrário: V local −1). A tira isolada
    (y 2) dá 1. Com d = 0,5, o V de 10 dos primeiros 0,4 m não conta."""
    barras = [((0.0, 1.0), (2.0, 1.0), 0.0, 4.0, 2.0, 2.0), ((2.0, 1.04), (0.0, 1.04), 2.0, 0.0, -1.0, -1.0),
              ((0.0, 2.0), (0.4, 2.0), 0.0, 1.0, 10.0, 10.0), ((0.4, 2.0), (2.0, 2.0), 1.0, 0.0, 1.0, 1.0),
              ((1.0, 0.0), (1.0, 2.0), 9.0, 9.0, 9.0, 9.0)]
    grupos = linhas(barras, (-0.1, 2.1, 0.5, 3.0), 0, 0.06)
    assert [g[0] for g in grupos] == [[1.0, 1.04], [2.0]]
    assert maximos(grupos[1][1], 0.0, 2.0, 0.5) == pytest.approx((1.0, 1.0), abs=1e-3)
    m, v = maximos(grupos[0][1], 0.0, 2.0, 0.5)
    assert (m, v) == pytest.approx((6.0, 3.0), abs=1e-3)
