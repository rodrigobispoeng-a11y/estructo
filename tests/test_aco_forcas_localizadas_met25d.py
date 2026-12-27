"""MET.25d: NBR 8800:2024, 5.7, com as contas à mão. HP 250 × 62,0 (d 246, bf 256, tw 10,5, tf 10,7 mm; raio 12,0 mm, da área da tabela) e um I
soldado de alma fina 500 × 250 × 6,3 × 12,5. fy = 345 MPa, mesa da viga de 9,7 mm."""
from __future__ import annotations

import math

import pytest

from estructo.aco import forcas_localizadas as fl
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao, secao_i

A = aco("ASTM A572 Gr. 50")
HP = secao("HP 250 × 62,0")
FINO = secao_i(0.500, 0.250, 0.0063, 0.0125)
LN = 0.0097


def test_flexao_da_mesa():
    # 6,25·10,7²·345/1,10 = 224,43 kN; a menos de 10·tf = 107 mm da ponta, a metade
    assert fl.flexao_da_mesa(HP, A, 0.108).rd == pytest.approx(224.43, abs=0.05)
    assert fl.flexao_da_mesa(HP, A, 0.106).rd == pytest.approx(112.21, abs=0.05)


def test_escoamento_da_alma():
    # k = 22,7: (113,5 + 9,7)·345·10,5 = 446,3 kN; até a altura da seção da ponta, (56,75 + 9,7)·345·10,5 = 240,7 kN
    assert fl.escoamento_da_alma(HP, A, LN, 0.247).rd == pytest.approx(446.3, abs=0.6)
    assert fl.escoamento_da_alma(HP, A, LN, 0.246).rd == pytest.approx(240.7, abs=0.4)


def test_enrugamento_da_alma():
    raiz = math.sqrt(200e3 * 345 * 12.5 / 6.3)                                       # 11.700 MPa
    base = 6.3 ** 2 / 1.1 * raiz / 1000                                              # 422,2 kN
    k = (6.3 / 12.5) ** 1.5                                                          # 0,3578
    assert fl.enrugamento_da_alma(FINO, A, LN, 0.25).rd == pytest.approx(0.66 * base * (1 + 3 * 9.7 / 500 * k))
    assert fl.enrugamento_da_alma(FINO, A, LN, 0.24).rd == pytest.approx(0.33 * base * (1 + 3 * 9.7 / 500 * k))
    # com 150 mm de atuação, ln/d = 0,3 > 0,2: 4·0,3 − 0,2 = 1,0
    assert fl.enrugamento_da_alma(FINO, A, 0.150, 0.24).rd == pytest.approx(0.33 * base * (1 + k))


def test_flambagem_lateral_da_alma():
    # h = 475; (475/6,3)/(6000/250) = 3,14 > 2,30: não ocorre. Com 12 m, 1,571: 16E·6,3³·12,5/(1,10·475²)·(0,94 + 0,37·1,571³)
    assert fl.flambagem_lateral_da_alma(FINO, 6.0) is None
    r = (475 / 6.3) / (12000 / 250)
    esperado = 16 * 200e3 * 6.3 ** 3 * 12.5 / (1.1 * 475 ** 2) * (0.94 + 0.37 * r ** 3) / 1000       # 40,30·2,3734 = 95,65 kN
    assert fl.flambagem_lateral_da_alma(FINO, 12.0).rd == pytest.approx(esperado) == pytest.approx(95.65, abs=0.1)


def test_instabilidade_da_alma_com_forcas_nas_duas_mesas():
    # 24·6,3³·√(200000·345)/(1,10·475) = 95,4 kN; a metade a menos de d/2 da ponta
    assert fl.instabilidade_da_alma(FINO, A, 0.25).rd == pytest.approx(95.4, abs=0.1)
    assert fl.instabilidade_da_alma(FINO, A, 0.24).rd == pytest.approx(47.7, abs=0.1)


def test_vale_o_menor():
    assert fl.na_tracao(HP, A, LN, 2.0).item == "5.7.2"
    assert fl.na_compressao(HP, A, LN, 2.0, 3.0).item == "5.7.3"
    assert fl.na_compressao(FINO, A, LN, 2.0, 6.0).item == "5.7.3" and fl.na_compressao(FINO, A, LN, 2.0, 6.0, par=True).item == "5.7.6"
