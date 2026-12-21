"""D-2434 (VI.11c2x): com as resistências convertidas de kgf/cm² (D-2429, `vigas_materiais_kgf_tqs`), o TQS leva o fck
NOMINAL da classe no αv2 = 1 − fck/250 e o fcd convertido no VRd2 (e no TRd2). Oráculo: contas à mão (NBR 6118:2023,
17.4.2.2 e 17.7.1.2), conferidas com o RELGER do TQS V25 da EST-OP-GEOMETRIA.

VRd2 = 0,27·αv2·fcd·bw·d, bw = 15 cm, d = 45,7 cm (Tipo V6 vão 1, 2º trecho, o mesmo do teste da D-2429):
- fcd = 29,41995/1,4 = 21,0143 MPa = 2,10143 kN/cm²;
- αv2 = 1 − 30/250 = 0,88 → VRd2 = 0,27 × 0,88 × 2,10143 × 15 × 45,7 = 342,26 kN = 34,90 tf (RELGER: 34,90);
- com o αv2 do fck convertido (1 − 29,42/250 = 0,88232): 343,17 kN = 34,99 tf (D-2429 sozinha, 0,3 % acima).
Os três tamanhos de viga do Tipo dão a mesma altura útil h − 4,25 com o αv2 nominal (34,94 tf na 15 × 50: d = 45,75;
27,30 na 15 × 40: d = 35,75; 56,76 na 20 × 60: d = 55,74) e h − 4,35 a 4,41 com o convertido.
TRd2 = 0,5·αv2·fcd·Ae·he·sen 2θ (17.7.1.2), θ = 45°: a mesma razão 0,88/0,88232 sobre o resultado da D-2429.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import cortante as ct
from estructo.vigas import dimensionamento as dm
from estructo.vigas import flexao as fx
from estructo.vigas import torcao as tc

FCD = 29.41995 / 1.4 / 10.0          # kN/cm²


def _conc():
    par = dm.materiais_do_calculo(dm.ParametrosViga(fck=30.0, materiais_kgf_tqs=True))
    return replace(fx.concreto(par.fck), fck_alpha_v2=30.0), par


def test_vrd2_com_alpha_v2_nominal_como_o_relger():
    conc, par = _conc()
    r = ct.dimensionar(15.0, 45.7, conc, 96.9, fywk=par.fywk)
    assert r.av2 == pytest.approx(0.88)
    assert r.vrd2 == pytest.approx(0.27 * 0.88 * FCD * 15.0 * 45.7, rel=1e-9)
    assert r.vrd2 / 9.80665 == pytest.approx(34.90, abs=0.005)              # RELGER, em tf
    # a Asw não depende do αv2 no modelo I (Vc0 e Vsw): igual à da D-2429
    r0 = ct.dimensionar(15.0, 45.7, fx.concreto(par.fck), 96.9, fywk=par.fywk)
    assert r.asw_calc == pytest.approx(r0.asw_calc, rel=1e-12)
    assert r0.vrd2 == pytest.approx(343.17, abs=0.01)


def test_trd2_com_alpha_v2_nominal():
    conc, par = _conc()
    t = tc.dimensionar(15.0, 50.0, conc, 500.0, 45.0, 4.3, fywk=par.fywk)
    t0 = tc.dimensionar(15.0, 50.0, fx.concreto(par.fck), 500.0, 45.0, 4.3, fywk=par.fywk)
    assert t.trd2 / t0.trd2 == pytest.approx(0.88 / (1.0 - 29.41995 / 250.0), rel=1e-9)


def test_concreto_sem_o_campo_fica_como_antes():
    c = fx.concreto(30.0)
    assert c.fck_do_alpha_v2 == 30.0
    assert replace(c, fck_alpha_v2=25.0).fck_do_alpha_v2 == 25.0
