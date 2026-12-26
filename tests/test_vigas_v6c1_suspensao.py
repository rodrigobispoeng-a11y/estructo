"""V.6c1: armadura de suspensão na viga que recebe outra (18.3.6), hipótese conservadora da D-293.

Oráculo à mão: Rd = 100 kN, CA-50 nos estribos, fywd = 500/1,15 = 434,8 MPa = 43,48 kN/cm²;
As,susp = 100/43,48 = 2,30 cm²; estribo fechado φ5 de 2 ramos suspende 2·π·0,5²/4 = 0,3927 cm²;
n = ⌈2,30/0,3927⌉ = ⌈5,86⌉ = 6, na zona h da viga que recebe (0,50 m), h/2 = 0,25 m de cada lado do eixo da viga
apoiada (Figura 18.4 da emenda de 2026; troca da zona bw + h aprovada pelo Eng. Rodrigo em 18/11/2026, D-293).
"""
from __future__ import annotations

import dataclasses
import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga

# estes testes são das dobradas e dos estribos de suspensão; o padrão passou a grampos em U (D-405)
SEM_GRAMPO = am.ParametrosArmacao(suspensao_grampo=False)


def _armada():
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    return res, am.armar_viga(res)


def test_estribos_de_suspensao_pelo_oraculo():
    res, arm = _armada()
    base = list(arm.estribos)
    [est] = am.suspender(arm, res, [am.CargaIndireta("V7", 2.0, 100.0, 0.15, 0.40)], SEM_GRAMPO)
    fywd = 50 / 1.15
    n = math.ceil((100 / fywd) / (2 * math.pi * 0.5 ** 2 / 4))
    assert n == 6 and est.qtd == n and est.suspensao == "V7"
    assert (est.s0, est.s1) == pytest.approx((2.0 - 0.25, 2.0 + 0.25))
    assert est.phi == base[0].phi and est.ramos == 2
    # mesma forma dos estribos da cortante: mesma marca, quantidade somada na tabela de ferros
    assert arm.marca(est) == arm.marca(base[0])
    [pos] = [p for p in arm.posicoes() if p.marca == arm.marca(est)]
    assert pos.quantidade == base[0].qtd + n
    assert any("suspensão de V7" in c[0] for c in arm.comprimentos)


def test_zona_limitada_pela_face_do_apoio_e_carga_sobre_apoio():
    res, arm = _armada()
    [est] = am.suspender(arm, res, [am.CargaIndireta("V8", 0.3, 50.0, 0.20, 0.60)], SEM_GRAMPO)
    assert est.s0 == pytest.approx(0.1) and est.s1 == pytest.approx(0.3 + 0.25)
    assert am.suspender(arm, res, [am.CargaIndireta("V9", 0.0, 50.0, 0.20, 0.60)], SEM_GRAMPO) == []
    assert any("V9 chega sobre um apoio" in a for a in arm.avisos)


def test_reacao_nao_positiva_e_carga_fora_da_viga():
    res, arm = _armada()
    n0 = [p.quantidade for p in arm.posicoes()]
    assert am.suspender(arm, res, [am.CargaIndireta("Vn", 2.0, -100.0, 0.15, 0.40),
                                   am.CargaIndireta("V0", 2.0, 0.0, 0.15, 0.40),
                                   am.CargaIndireta("Vf", 9.0, 50.0, 0.15, 0.40)], SEM_GRAMPO) == []
    assert [p.quantidade for p in arm.posicoes()] == n0
    assert sum("não puxa" in a for a in arm.avisos) == 2 and any("Vf chega fora" in a for a in arm.avisos)


def test_espacamento_apertado_vira_aviso():
    """Rd = 800 kN junto à face: n = ⌈(800/43,48)/0,3927⌉ = 47 estribos de 0,10 a 0,35 m (h/2 = 0,25 m além do eixo), com os da cortante, abaixo de
    7 cm."""
    res, arm = _armada()
    [est] = am.suspender(arm, res, [am.CargaIndireta("Vg", 0.10, 800.0, 0.15, 0.40)], SEM_GRAMPO)
    assert est.qtd == math.ceil((800 / (50 / 1.15)) / (2 * math.pi * 0.5 ** 2 / 4)) == 47
    assert any("Suspensão de Vg" in a and "vibrador" in a for a in arm.avisos)


def test_balanco_e_estribos_de_quatro_ramos():
    """Balanço de 1,5 m à direita: a zona para no cobrimento da ponta (6,5 − 0,025); com estribos de 4 ramos no vão,
    a suspensão usa estribos fechados de 2 ramos (2·A1 cada)."""
    viga = _viga([0.0, 5.0], balanco_dir=1.5)
    xs = [i / 64 for i in range(int(6.5 * 64) + 1)]
    ms = [(-12.0 * (6.5 - x) ** 2 / 2 if x > 5.0 else 12.0 * x * (5.0 - x) / 2 - 13.5 * x / 5) for x in xs]
    from estructo.vigas.esforcos import ELU, DiagramaViga
    vs = [(ms[i + 1] - ms[i]) * 64 for i in range(len(xs) - 1)] + [0.0]
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (DiagramaViga("E", ELU, tuple(xs), tuple(ms),
                                                                                 tuple(vs)),)), _par(ramos=4))
    arm = am.armar_viga(res)
    [est] = am.suspender(arm, res, [am.CargaIndireta("Vb", 6.4, 60.0, 0.15, 0.40)], SEM_GRAMPO)
    assert est.s1 == pytest.approx(6.5 - 0.025) and est.ramos == 2
    assert est.qtd == math.ceil((60 / (50 / 1.15)) / (2 * math.pi * 0.5 ** 2 / 4))


def test_suspensao_com_estribo_de_4_ramos_abraca_a_largura_toda():
    """AUD (24/12/2026): com 4 ramos, cada estribo entrelaçado da cortante tem 2/3 da largura, mas a suspensão abraça a face
    de baixo inteira (D-405: fundo = bw − 2c − 2φt). À mão, viga de 60 × 50, c = 2,5 cm, ø5: estribo externo de 55 cm;
    entrelaçado (55 − 0,5)·2/3 + 0,5 = 36,8 → 37 cm; grampo 55 − 2·0,5 = 54 cm (saía 36)."""
    viga = dataclasses.replace(_viga([0.0, 5.0]), b=0.60)
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par(ramos=4))
    arm = am.armar_viga(res)
    [cortante] = arm.estribos
    assert cortante.ramos == 4 and cortante.b == 37
    carga = am.CargaIndireta("V7", 2.5, 100.0, 0.15, 0.40)
    [grampo] = am.suspender(arm, res, [carga])
    assert grampo.largura == 54 and grampo.comprimento == 2 * (grampo.perna + grampo.gancho) + 54
    [est] = am.suspender(am.armar_viga(res), res, [carga],
                         am.ParametrosArmacao(suspensao_grampo=False, suspensao_dobrada=False))
    assert est.b == pytest.approx(55) and est.ramos == 2
