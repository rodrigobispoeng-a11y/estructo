"""V.6c1: armadura de suspensão na viga que recebe outra (18.3.6), hipótese conservadora da D-293.

Oráculo à mão: Rd = 100 kN, CA-50 nos estribos, fywd = 500/1,15 = 434,8 MPa = 43,48 kN/cm²;
As,susp = 100/43,48 = 2,30 cm²; estribo fechado φ5 de 2 ramos suspende 2·π·0,5²/4 = 0,3927 cm²;
n = ⌈2,30/0,3927⌉ = ⌈5,86⌉ = 6, na zona bw + h = 0,15 + 0,40 = 0,55 m centrada no eixo da viga apoiada.
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga


def _armada():
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    return res, am.armar_viga(res)


def test_estribos_de_suspensao_pelo_oraculo():
    res, arm = _armada()
    base = list(arm.estribos)
    [est] = am.suspender(arm, res, [am.CargaIndireta("V7", 2.0, 100.0, 0.15, 0.40)])
    fywd = 50 / 1.15
    n = math.ceil((100 / fywd) / (2 * math.pi * 0.5 ** 2 / 4))
    assert n == 6 and est.qtd == n and est.suspensao == "V7"
    assert (est.s0, est.s1) == pytest.approx((2.0 - 0.275, 2.0 + 0.275))
    assert est.phi == base[0].phi and est.ramos == 2
    # mesma forma dos estribos da cortante: mesma marca, quantidade somada na tabela de ferros
    assert arm.marca(est) == arm.marca(base[0])
    [pos] = [p for p in arm.posicoes() if p.marca == arm.marca(est)]
    assert pos.quantidade == base[0].qtd + n
    assert any("suspensão de V7" in c[0] for c in arm.comprimentos)


def test_zona_limitada_pela_face_do_apoio_e_carga_sobre_apoio():
    res, arm = _armada()
    [est] = am.suspender(arm, res, [am.CargaIndireta("V8", 0.3, 50.0, 0.20, 0.60)])
    assert est.s0 == pytest.approx(0.1) and est.s1 == pytest.approx(0.3 + 0.4)
    assert am.suspender(arm, res, [am.CargaIndireta("V9", 0.0, 50.0, 0.20, 0.60)]) == []
    assert any("V9 chega sobre um apoio" in a for a in arm.avisos)
