"""PRE.16c (24/12/2026, D-2821): dente Gerber e apoio sem recorte da viga pré-moldada (NBR 9062:2017, 7.3 a 7.5), que desde a
PRE.16e é a opção «pela norma» (a regra adotada está em test_ponta_adotada_pre16e.py).

Oráculo à mão. Viga 20 × 70 com dente 25 × 35, fck 40, cobrimento 2,5, estribo ø 5, d da viga 66 cm, reação de cálculo
80 kN, γn = 1,2 e Hd = 0,165·Vd: Vd = 96 kN, Hd = 15,84 kN, fyd = 500/1,15 = 434,78 MPa, Vd/fyd = 960/434,78 = 2,2080 cm².
- suspensão em 66/4 = 16,5 cm; a = 12,5 + 2,5 + 8,25 = 23,25 cm;
- tirante ø 12,5: d = 35 − 2,5 − 0,5 − 0,625 = 31,375 cm; a/d = 0,74104; As,v = 0,84104 × 2,2080 = 1,8570;
  + 158,4/434,78 = 0,3643 → 2,2213 cm² (mínimo 0,04 × 40/500 × 20 × 31,375 = 2,008); um laço de 2 ø 12,5 = 2,454;
- biela: 96/(0,20 × 0,31375) = 1530 kPa; 0,18 × 0,85 × 28,571/√(0,81 + 0,54914) = 3,750 MPa;
- costura: 0,4 × 1,8570 = 0,7428 cm² em 2/3 × 31,375 = 20,9 cm: 3 laços de ø 5 (1,178 cm²), a 6,97 cm;
- estribos do dente: 0,0015 × 20 × 35 = 1,05 cm²; a cada 5 cm em 25 cm: 5 ø 5;
- suspensão: ø 5 pediria 6 (cabem 5 a 4 cm); ø 6,3: 2,2080/(2 × 0,3117) = 3,54 → 4.
Apoio sem recorte com a mesma reação: tirante (96/1,2 + 15,84)/43,478 = 2,2043 cm²; costuras 96/(8 × 43,478) = 0,2760 cm².
"""
from dataclasses import replace

import pytest

from estructo.concreto import ancoragem as anc
from estructo.vigas import ponta_pre_moldada as pt

VIGA = pt.DadosPonta(80.0, 0.20, 0.20, 0.70, 0.66, (0.25, 0.35), 40.0, barras=(2, 20.0), fracao_h=0.165, pela_norma=True)


def test_dente():
    r = pt.dimensionar(VIGA)
    assert (r.vd, r.hd, r.a) == pytest.approx((96.0, 15.84, 0.2325))
    assert r.d == pytest.approx(0.31375)
    n = r.necessarias
    assert n["tirante"] == pytest.approx(2.2213, abs=1e-3)
    assert (r.tirante.camadas, r.tirante.phi) == (1, 12.5)
    assert (r.tau_wd, r.tau_wu) == pytest.approx((1.530, 3.750), abs=2e-3)
    assert n["costura"] == pytest.approx(0.7428, abs=1e-3)
    assert (r.costura.camadas, r.costura.phi) == (3, 5.0)
    assert n["estribos"] == pytest.approx(1.05)
    assert (r.estribos.quantidade, r.estribos.phi, r.estribos.espacamento_cm) == (5, 5.0, 5.0)
    assert n["suspensao"] == pytest.approx(2.2080, abs=1e-3)
    assert (r.suspensao.quantidade, r.suspensao.phi) == (4, 6.3)
    assert r.fim_dos_verticais == pytest.approx(0.25 + 0.165)


def test_comprimentos_dos_lacos():
    """Tirante: 25 − 2,5 + (66 − 31,375) + lb em má aderência; costura: 25 − 2,5 + 1,5·lb. A largura é 20 − 5 − 1 = 14."""
    r = pt.dimensionar(VIGA)
    fctd = 0.7 * 0.3 * 40.0 ** (2 / 3) / 1.4
    lb = 1.25 / 4 * (500 / 1.15) / (2.25 * 0.7 * fctd)
    assert r.tirante.perna_cm == pytest.approx(22.5 + 34.625 + lb, abs=1.0)
    assert r.tirante.perna_cm >= 22.5 + 34.625 + lb
    assert r.costura.perna_cm == pytest.approx(22.5 + 1.5 * anc.lb(40.0, 5.0, "CA-60", False) / 10.0, abs=1.0)
    assert r.tirante.largura_cm == 14 and r.tirante.comprimento_cm == 2 * r.tirante.perna_cm + 14
    assert r.tirante.y[0] == pytest.approx(0.35 + 0.025 + 0.005 + 0.00625)
    assert all(b - a >= 0.05 - 1e-9 for a, b in zip(r.costura.y, r.costura.y[1:]))
    assert r.costura.y[-1] < 0.70 - 0.025


def test_ancoragem_das_barras_de_baixo():
    """2 ø 20 em 16,5 − 2,5 = 14 cm com gancho: lb (boa, fck 40) = 2/4 × 434,8/(2,25 × 1,7544) = 55,1 cm; ancora 14/38,55 =
    0,363 de 6,283 = 2,282 cm² > 0,5 × 2,2080: ficam os 2 laços mínimos. Com 2 ø 10, 14/19,28 × 1,571 = 1,141 ≥ 1,104."""
    r = pt.dimensionar(VIGA)
    assert (r.adicionais.camadas, r.necessarias["adicionais"]) == (2, 0.0)
    folgada = pt.dimensionar(replace(VIGA, barras=(2, 10.0)))
    assert folgada.necessarias["adicionais"] == 0.0
    pede = pt.dimensionar(replace(VIGA, barras=(2, 10.0), al_d=1.0))
    assert pede.necessarias["adicionais"] == pytest.approx(2.2080 - 1.141, abs=5e-3)
    assert pede.adicionais.area >= pede.necessarias["adicionais"]


def test_dente_muito_curto_usa_atrito():
    """Dente 10 × 60 na viga 30 × 100 (d 95): a = 5 + 2,5 + 11,875 = 19,375 cm; a/d < 0,5: 0,8/(1,4) = 0,5714·Vd/fyd e a biela de
    3,0 + 0,9·ρ·fyd, até 0,27 × (1 − 40/250) × 28,571 = 6,48 MPa."""
    r = pt.dimensionar(pt.DadosPonta(300.0, 0.30, 0.30, 1.0, 0.95, (0.10, 0.60), 40.0, barras=(4, 20.0), fracao_h=0.165,
                                     pela_norma=True))
    assert r.a / r.d < 0.5
    as_v = 0.8 / 1.4 * 360.0 * 10 / 434.7826
    minimo = 0.04 * 40 / 500 * 30 * r.d * 100
    assert r.necessarias["tirante"] == pytest.approx(max(as_v + 0.165 * 360 * 10 / 434.7826, minimo))
    rho = r.tirante.area / (30 * r.d * 100)
    assert r.tau_wu == pytest.approx(min(3.0 + 0.9 * rho * 434.7826, 6.48), abs=1e-3)


def test_recusas():
    with pytest.raises(pt.PontaNaoAtende, match="a/d"):
        pt.dimensionar(replace(VIGA, dente=(0.40, 0.30)))
    with pytest.raises(pt.PontaNaoAtende, match="biela|cabe"):
        pt.dimensionar(replace(VIGA, reacao=400.0))


def test_apoio_sem_recorte():
    r = pt.dimensionar(replace(VIGA, dente=None))
    assert r.necessarias["tirante"] == pytest.approx(2.2043, abs=1e-3)
    assert r.necessarias["costura"] == r.necessarias["estribos"] == pytest.approx(0.2760, abs=1e-3)
    assert (r.tirante.camadas, r.tirante.phi) == (1, 12.5)
    assert r.costura.camadas == 3 and r.estribos.quantidade == 3
    assert r.suspensao is None and r.fim_dos_verticais == pytest.approx(0.20)
