"""ELS-W da calculadora protendida pela NBR 6118, 17.3.3.2 (decisão do Eng. Rodrigo, 06/12/2026: pela norma, sem
copiar o V-PRO).

Oráculos à mão:
- estádio II, flexão simples (N = 0), bw = 30, d = 45 cm, As = 2,0 cm², αe = 15, M = 50 kN·m:
  0,5·bw·x² = αe·As·(d − x) → x² + 2x − 90 = 0 → x = −1 + √91 = 8,539 cm;
  σs = M/(As·(d − x/3)) = 5000/(2·42,154) = 59,31 kN/cm² = 593,1 MPa;
- wk (17.3.3.2) com φ = 10 mm, η1 = 2,25, Es = 210 GPa, fctm(C25) = 0,3·25^(2/3) = 2,565 MPa, ρr = 2/(30·12,5):
  k = 10/(12,5·2,25)·593/210000 = 1,004e-3; w1 = k·3·593/2,565 = 0,696 mm; w2 = k·(4/0,005333 + 45) = 0,798 mm;
  wk = 0,696 mm;
- V1 do EST-VPRO (esforços do TQS): maior tração na frequente 1,33 MPa < 1,5·fctk,inf = 1,5·0,7·2,565 = 2,69 MPa
  → seção não fissura, wk = 0 (o V-PRO dá 0,003 mm; ver D-899).
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.protensao import vpro
from tests.test_vpro_vp7 import _v1_do_tqs


def test_estadio_ii_flexao_simples_a_mao():
    x, s = vpro.sigma_s_estadio_ii(30.0, 50.0, 45.0, 2.0, 0.0, 50.0)
    assert x == pytest.approx(-1.0 + math.sqrt(91.0), abs=1e-3)
    assert s == pytest.approx(5000.0 / (2.0 * (45.0 - x / 3.0)) * 10.0, rel=1e-4)
    assert s == pytest.approx(593.1, abs=0.2)


def test_estadio_ii_com_normal_equilibra_forcas_e_momentos():
    bw, h, d, as_, n, m = 30.0, 50.0, 45.0, 3.0, 300.0, 120.0
    x, s = vpro.sigma_s_estadio_ii(bw, h, d, as_, n, m)
    sc = s / 10.0 * x / (15.0 * (d - x))                      # kN/cm², pelo triângulo de deformações
    c, t = 0.5 * bw * x * sc, as_ * s / 10.0
    assert c - t == pytest.approx(n, rel=1e-6)
    assert c * (h / 2 - x / 3) + t * (d - h / 2) == pytest.approx(m * 100.0, rel=1e-6)
    # mais compressão, menos tensão na passiva
    assert vpro.sigma_s_estadio_ii(bw, h, d, as_, 0.0, m)[1] > s


def test_wk_da_norma_a_mao():
    assert vpro.wk_nbr(593.0, 10.0, 2.565, 2.0 / (30.0 * 12.5)) == pytest.approx(0.6963, abs=5e-4)
    assert vpro.wk_nbr(0.0, 10.0, 2.565, 0.01) == 0.0


def test_v1_do_tqs_nao_fissura():
    w = vpro.els_w(vpro.calcular(_v1_do_tqs()))
    assert not w["fissurada_inf"].any() and not w["fissurada_sup"].any()
    assert float(np.max(w["inf"])) == 0.0 and float(np.max(w["sup"])) == 0.0


def test_viga_fissurada_wk_pelas_parcelas():
    v = vpro.viga_avulsa("V", 1000.0, 30.0, 30.0, 30.0, 50.0, 25.0, 140.0, 90.0)
    r = vpro.calcular(v)
    w = vpro.els_w(r)
    i = int(np.argmax(w["inf"]))
    assert w["fissurada_inf"][i] and w["inf"][i] > 0.0
    e = r.esforcos
    m = e["mg_els"][i] + r.par.psi1 * e["mqe_max"][i] + r.mpinf_iso[i] + r.mpinf_hip[i]
    n = r.pinf[i] + e["n_els"][i]
    as_ = max(r.as_inf[i], r.ato["As_inf"][i], vpro.as_minima(r))
    _x, s = vpro.sigma_s_estadio_ii(30.0, 50.0, 45.0, as_, n, m)
    assert w["inf"][i] == pytest.approx(vpro.wk_nbr(s, 10.0, 0.3 * 25 ** (2 / 3), as_ / (30.0 * 12.5)), rel=1e-9)
