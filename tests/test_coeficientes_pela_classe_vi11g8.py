"""VI.11g8 (revisão da D-2429 e da D-2430): com o fck convertido de kgf/cm² como o TQS (C50 = 500 × 0,0980665 = 49,03325 MPa),
só o fcd leva o convertido; ηc, αc, λ, εcu, x/d (NBR 6118:2023, 8.2.10.1, 17.2.2, 14.6.4.3) e αv2 (17.4.2.2, 22.3.2) saem da
classe. Oráculos: contas à mão abaixo, sem usar o código testado."""
import math

import pytest

from estructo.fundacoes.blocos import bielas
from estructo.fundacoes.sapatas import flexao as sf
from estructo.fundacoes.sapatas import puncao as sp
from estructo.fundacoes.sapatas.sapatacalc import design, rules
from estructo.lajes import dimensionamento as ld
from estructo.vigas import flexao as fx

C50 = 49.03325                         # MPa: 500 kgf/cm²
C55 = 53.936575                        # MPa: 550 kgf/cm²
C30 = 29.41995                         # MPa: 300 kgf/cm²
ETA_50 = 0.8 ** (1 / 3)                # 0,92832: (40/50)^(1/3); com 49,03 seria 0,93438
FYK = 490.3325                         # MPa: 5000 kgf/cm²


def as_mao(md, b, d, sigma, fyd):
    """cm²: bloco retangular; y = d − √(d² − 2·Md/(σ·b)), As = Md/(fyd·(d − y/2)); kN, cm."""
    y = d - math.sqrt(d * d - 2.0 * md / (sigma * b))
    return md / (fyd * (d - y / 2.0))


def test_viga_c50():
    c = fx.concreto(C50)
    assert c.fcd == pytest.approx(3.50237, abs=1e-5)                  # 49,03325/14
    assert c.eta_c == pytest.approx(ETA_50, rel=1e-12)
    assert c.sigma_cd == pytest.approx(2.763619, abs=1e-6)            # 0,85 × 0,928318 × 3,502375


def test_viga_c55_pelo_grupo_ii():
    c = fx.concreto(C55)
    assert c.lam == pytest.approx(0.7875)                             # 0,8 − 5/400
    assert c.alpha_c == pytest.approx(0.82875)                        # 0,85 × (1 − 5/200)
    assert c.eps_cu == pytest.approx(0.0026 + 0.035 * 0.35 ** 4)
    assert c.eta_c == pytest.approx((40.0 / 55.0) ** (1 / 3))
    assert c.xd_lim == 0.35


def test_ate_c40_e_fck_digitado_nao_mudam():
    assert fx.concreto(C30).eta_c == 1.0
    assert fx.concreto(40 * 0.980665).eta_c == 1.0
    livre = fx.concreto(49.0)                                         # 49 MPa digitado não é classe convertida
    assert livre.eta_c == pytest.approx((40.0 / 49.0) ** (1 / 3))


def test_laje_c50():
    # h = 16, d = 13 cm, Md = 60 kN·m/m
    esperado = as_mao(6000.0, 100.0, 13.0, 0.85 * ETA_50 * C50 / 14.0, FYK / 11.5)
    assert ld.as_flexao(60.0, 0.16, 0.13, C50, FYK) == pytest.approx(esperado, rel=1e-6)


def test_sapata_c50():
    m = sf.Materiais(C50, FYK)
    assert m.sigma_cd == pytest.approx(27636.19, abs=0.01)            # kPa
    assert sp.tau_rd2(m) == pytest.approx(7565.13, abs=0.01)          # 0,27 × 0,80 × 35023,75


def test_sapatacalc_c50_leva_eta_c():
    ac, lam = rules.bloco(C50)
    assert (ac, lam) == (pytest.approx(0.85 * ETA_50), 0.8)
    assert rules.bloco(C30) == (0.85, 0.8)
    assert rules.alfa_v2(C50) == pytest.approx(0.8)
    # b = 2,0 m, d = 0,55 m, Md = 1500 kN·m
    r = design.armadura_flexao(1500.0, 2.0, 0.55, 0.60, design.Materiais(C50, FYK, 1.4, 1.15, 12.5, 0.0))
    esperado = as_mao(150000.0, 200.0, 55.0, 0.85 * ETA_50 * C50 / 14.0, FYK / 11.5)
    assert r["As"] * 1e4 == pytest.approx(esperado, rel=1e-9)


def test_limites_do_bloco_como_o_bloco_lst():
    """BLOCO.LST, fck = 300 kgf/cm²: 0,85 × 0,88 × 300/1,4 = 160,3 e 0,72 × 0,88 × 300/1,4 = 135,8 kgf/cm²."""
    lim = bielas.limites_nos(C30)
    assert lim["CCC"] / 98.0665 == pytest.approx(160.3, abs=0.05)
    assert lim["CCT"] / 98.0665 == pytest.approx(135.8, abs=0.05)
