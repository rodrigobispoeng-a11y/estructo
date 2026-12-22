"""D-2250 e D-2251 (13/12/2026, thread «Validar as calculadoras contra as do TQS»; regra do Eng. Rodrigo de 13/12:
análise e dimensionamento seguem as escolhas do TQS, a da norma fica como opção nos critérios).

Oráculo à mão do caso de fábrica da calculadora de fissuras do TQS V26 (R 20 × 60, C25, As = 6,00 cm² tracionada a
3,4 cm da face, As′ = 2,40 cm² a 3,4 cm da face oposta, barra equivalente Ø = √(4·6/π) = 2,764 cm, M = 77,4 kN·m):
- αe = 210 000/24 150 = 8,696; estádio II com As e As′: 10·x² + αe·(As + As′)·x − αe·(As·d + As′·d′) = 0, d = 56,6;
- σs = αe·M·(d − x)/I2; ρr = As/(bw·(3,4 + 7,5·2,764)) (região de envolvimento 20 × 24,13, a do TQS);
- 17.3.3.2: wk1 = Ø/(12,5·η1)·σs/Es·(4/ρr + 45); wk2 = Ø/(12,5·η1)·σs/Es·3σs/fctm, fctm = 0,3·25^(2/3).
O TQS dá wk1 = 0,94 e wk2 = 0,73 mm por estas duas expressões (na ordem dele, ao contrário) e informa 0,94, a maior;
com η1 = 1 o cálculo à mão fica a menos de 4 % (σs do TQS 2 % menor).

Seção T da calculadora de flexão composta do TQS: 20/80 × 50, hf = 10, C25, d′ = 2,5, Mk = 200 kN·m: As = 14,45 cm²,
As,mín = 1,50 cm² = 0,15 % de bw·h (o Estructo dava 0,15 % da área da T, 1600 cm² → 2,40).
"""
from __future__ import annotations

import math

import pytest

from estructo import criterios as cr
from estructo.vigas import els
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm

BW, H, AS, ASC, DL, PHI = 20.0, 60.0, 6.0, 2.4, 3.4, 27.64
FCTM = 0.3 * 25 ** (2 / 3)


def _mao(eta1: float):
    ae = 210000 / 24150
    d = H - DL
    a, b, c = BW / 2, ae * (AS + ASC), -ae * (AS * d + ASC * DL)
    x = (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)
    i2 = BW * x ** 3 / 3 + ae * AS * (d - x) ** 2 + ae * ASC * (x - DL) ** 2
    sigma = ae * 7740 * (d - x) / i2                                           # kN/cm²
    rho = AS / (BW * (DL + 7.5 * PHI / 10))
    base = PHI / (12.5 * eta1) * sigma / 21000
    return base * (4 / rho + 45), base * 3 * sigma / (FCTM / 10)


def _calc(eta1: float, wk_maior: bool):
    arm = els.Armadura(AS, H - DL, ASC, DL, PHI, DL)
    return els.fissuracao(fx.Secao(BW, H, BW, 0.0), True, arm, 7740.0, fx.concreto(25), 210000 / 24150, 21000.0,
                          eta1, 0.3, wk_maior)


def test_wk_e_a_maior_das_duas_como_o_tqs():
    w1, w2 = _mao(2.25)
    f = _calc(2.25, True)
    assert (f.wk1, f.wk2) == pytest.approx((w1, w2), rel=1e-3)
    assert f.wk == pytest.approx(max(w1, w2), rel=1e-3)


def test_com_o_criterio_desligado_volta_a_menor_da_norma():
    w1, w2 = _mao(2.25)
    assert _calc(2.25, False).wk == pytest.approx(min(w1, w2), rel=1e-3)


def test_com_eta1_unitario_fica_perto_da_calculadora_do_tqs():
    f = _calc(1.0, True)
    assert f.wk == pytest.approx(0.94, rel=0.04)                 # TQS V26, «abertura característica máxima»
    assert min(f.wk1, f.wk2) == pytest.approx(0.73, rel=0.04)


def test_minimo_da_t_sobre_bw_h_como_o_tqs():
    r = fx.dimensionar(20, 50, 2.5, 25, 20000.0, bf=80, hf=10)
    assert r.as_min == pytest.approx(0.0015 * 20 * 50)
    assert r.as_calc == pytest.approx(14.45, rel=0.01)            # TQS V26: 14,45 cm²
    antes = fx.dimensionar(20, 50, 2.5, 25, 20000.0, bf=80, hf=10, crit=pm.Criterios(as_min_t_pela_alma=False))
    assert antes.as_min == pytest.approx(0.0015 * (20 * 50 + 60 * 10))


def test_retangular_nao_muda():
    r = fx.dimensionar(20, 50, 2.5, 25, 10000.0)
    assert r.as_min == pytest.approx(1.50) and r.as_calc == pytest.approx(7.70, rel=0.01)    # TQS V26: 7,70 cm²


def test_criterios_no_catalogo_com_o_padrao_do_tqs():
    assert bool(cr.valor_efetivo("vigas_wk_maior", (), "NBR 6118:2023").valor) is True
    # D-2234 (14/12/2026): no edifício, o CAD/Vigas do TQS usa a área total da T; a calculadora segue com bw·h
    assert bool(cr.valor_efetivo("vigas_as_min_t_pela_alma", (), "NBR 6118:2023").valor) is False
    assert pm.Criterios().as_min_t_pela_alma is True


def test_minimo_da_t_no_edificio_pela_area_total_como_o_cad_vigas():
    """Oráculo do CAD/Vigas do TQS V26 na obra-padrão (VGESFS/RELGER, Tipo V9): As,mín = 2,25 cm² = 0,15 % de 1500 cm²
    (área total da T); aqui a T 20/80 × 50 da calculadora: 0,15 % de (20·50 + 60·10) = 2,40 cm²."""
    crit = pm.Criterios(as_min_t_pela_alma=bool(cr.valor_efetivo("vigas_as_min_t_pela_alma", (), "NBR 6118:2023").valor))
    r = fx.dimensionar(20, 50, 2.5, 25, 2000.0, bf=80, hf=10, crit=crit)
    assert r.as_min == pytest.approx(2.40)
