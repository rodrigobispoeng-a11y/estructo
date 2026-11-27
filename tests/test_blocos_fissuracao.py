"""Q.6e: abertura de fissuras nos tirantes do bloco (NBR 6118:2023, 17.3.3.2), com cálculo à mão no teste."""
from __future__ import annotations

import math

import pytest

from estructo.fundacoes.blocos import fissuracao as fs
from estructo.fundacoes.blocos.cargas import ELU, FREQUENTE, Combinacao
from estructo.fundacoes.blocos.criterios import parametros
from tests.test_blocos_bielas import bloco_quatro, so_n


def test_abertura_a_mao():
    """T = 300 kN em 5 ø16 a 15 cm, c = 5 cm, fck 30, CA-50.
    - As = 5·π·1,6²/4 = 10,053 cm²; σs = 300/10,053 = 29,842 kN/cm² (298 MPa);
    - Acri = mín(15; 15·1,6 = 24)·(5 + 0,8 + 7,5·1,6) = 15·17,8 = 267 cm²; ρri = 2,0106/267 = 0,0075304;
    - fctm = 0,3·30^(2/3) = 2,8965 MPa; η1 = 2,25; Es = 21000 kN/cm²;
    - base = 16/(12,5·2,25)·29,842/21000 = 0,56889·0,0014211 = 0,00080844;
    - wk1 = base·(4/0,0075304 + 45) = 0,00080844·576,18 = 0,4658 mm;
    - wk2 = base·3·29,842/0,28965 = 0,00080844·309,08 = 0,2499 mm; wk = 0,2499 ≤ 0,3: atende."""
    r = fs.abertura(300.0, 5, 16.0, 15.0, 5.0, 30.0)
    a = math.pi * 1.6 ** 2 / 4
    sigma = 300 / (5 * a)
    assert r.sigma_s == pytest.approx(sigma, rel=1e-12) and sigma == pytest.approx(29.842, rel=1e-4)
    assert r.acri == pytest.approx(267.0, rel=1e-12)
    rho = a / 267.0
    assert r.rho_r == pytest.approx(rho, rel=1e-12)
    fctm = 0.3 * 30 ** (2 / 3)
    base = 16 / (12.5 * 2.25) * sigma / 21000
    assert r.wk1 == pytest.approx(base * (4 / rho + 45), rel=1e-9)
    assert r.wk2 == pytest.approx(base * 3 * sigma / (fctm / 10), rel=1e-9)
    assert r.wk1 == pytest.approx(0.4658, abs=2e-4) and r.wk2 == pytest.approx(0.2499, abs=2e-4)
    assert r.wk == r.wk2 and r.ok


def test_espacamento_largo_limita_a_15_fi_e_excesso_reprova():
    """s = 30 cm > 15φ = 24 cm: largura de 24 cm (Acri = 24·17,8 = 427,2 cm²). Com T = 600 kN em 5 ø16, σs = 59,68
    kN/cm²: wk2 = 4·0,2499 = 1,00 mm (wk2 ∝ σs²) > 0,3 mm, reprova."""
    r = fs.abertura(600.0, 5, 16.0, 30.0, 5.0, 30.0)
    assert r.acri == pytest.approx(24.0 * 17.8, rel=1e-12)
    assert r.wk2 == pytest.approx(4 * fs.abertura(300.0, 5, 16.0, 15.0, 5.0, 30.0).wk2, rel=1e-9)
    assert not r.ok


def test_tracao_frequente_da_trelica():
    """Combinação frequente com Nk,freq = 1500 kN no bloco de 4 estacas, com os critérios do teste de Blévot (β = 1,
    tg θ mínima 1, d' = c + φ/2 = 0,05 + 0,05 = 0,10 m com φ de 100 mm só para fixar d = 1,00 m): cada tirante de lado
    = N·(2e − ap)/(16·d) = 1500·(2·1,5 − 0,4)/16 = 243,75 kN. A combinação ELU não entra."""
    from dataclasses import replace
    crit = replace(parametros(), beta=1.0, tg_min=1.0, phi_d_linha=100.0)
    b = bloco_quatro()
    freq = Combinacao("FREQ1", FREQUENTE, (), so_n(1500), False)
    elu = Combinacao("ELU1", ELU, (), so_n(3000), False)
    t = fs.tracoes_frequentes(b, [freq, elu], crit)
    assert set(t) == {("x", -0.75), ("x", 0.75), ("y", -0.75), ("y", 0.75)}
    for f, nome in t.values():
        assert nome == "FREQ1"
        assert f == pytest.approx(1500 * (2 * 1.5 - 0.4) / 16 / 1.0, rel=1e-6)


@pytest.mark.parametrize("args", [(100.0, 0, 16.0, 15.0, 5.0, 30.0), (100.0, 3, 16.0, 15.0, 5.0, 30.0, 450.0)])
def test_entradas_invalidas(args):
    with pytest.raises(ValueError):
        fs.abertura(*args)
