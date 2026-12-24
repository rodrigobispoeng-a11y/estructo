"""D-2731: a zona de negativos do apoio extremo lê o momento na parábola, não na corda entre as estações.

Oráculo à mão (kN, m): viga 15 × 50 biapoiada, eixos em 0 e 6,00, M(x) = 20·x·(6 − x) − 100·(1 − x/6), V = dM/dx = 136,667 − 40·x.
Pontos a cada 0,50 m: M(0,50) = 55 − 91,667 = −36,667 e M(1,00) = 100 − 83,333 = +16,667 → k = 2, a = 2·2·0,50 = 2,00 m.
Estações do diagrama em 0; 2,40; 3,60; 4,80 e 6,00: M(0) = −100, M(2,40) = 172,8 − 60 = +112,8. A corda dá, em 1,00,
−100 + 212,8/2,4 = −11,333 (negativo) e, em 1,50, −100 + 212,8·1,5/2,4 = +33 → k = 3, a = 3,00 m.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

ESTACOES = (0.0, 2.4, 3.6, 4.8, 6.0)


def _m(x):
    return 20.0 * x * (6.0 - x) - 100.0 * (1.0 - x / 6.0)


def _viga():
    apoios = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 5.9, 6.1))
    return VigaEntrada("V1", "V1", 0.15, 0.50, 6.0, apoios, (VaoViga(1, 0.1, 5.9, apoios[0], apoios[1]),),
                       mesas=((0.0, 6.0, 0.40, 0.10, 0.40, 0.10),))


def _esforco():
    return EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, ESTACOES, tuple(_m(x) for x in ESTACOES),
                                                     tuple(120.0 + 100.0 / 6.0 - 40.0 * x for x in ESTACOES)),))


def test_corda_conta_um_ponto_a_mais_e_a_parabola_nao():
    ent, esf = _viga(), _esforco()
    env, diag = esf.envoltoria(ELU), esf.diagramas[0]
    assert diag.valor("m", 1.0) == pytest.approx(-11.333, abs=1e-3)
    assert diag.momento(1.0) == pytest.approx(16.667, abs=1e-3)
    assert dm.zona_negativa_extremo(ent, env, ent.apoios[0]) == pytest.approx(3.0)
    assert dm.zona_negativa_extremo(ent, env, ent.apoios[0], m_min=diag.momento) == pytest.approx(2.0)


def test_dimensionamento_usa_a_mesa_da_parabola():
    par = dm.ParametrosViga(fck=25.0)
    res = dm.dimensionar_viga(_viga(), _esforco(), replace(par, crit=replace(par.crit, mesa_apoio_extremo_tqs=True)))
    sf = min((s for s in res.flexao if s.md < 0), key=lambda s: abs(s.s))
    assert sf.resultado.sec.bf == pytest.approx(15.0 + 2 * 20.0)          # 0,1·a = 0,20 m por lado
