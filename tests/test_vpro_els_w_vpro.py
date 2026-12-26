"""ELS-W (wk) da calculadora protendida conferido com o V-PRO do TQS, seção a seção (D-1190, 06/12/2026).

Oráculo: a saída do V-PRO-TQS 26.8 (C:\\TQS\\EST-VPRO\\SUPERIOR\\VIGAS\\0003_VPR.DAT, tag `slsW` = [x, wk1, wk2] em mm e
`slsF` = [x, σ da fibra mais tracionada, σ da outra] em kN/m²), lida no notebook do Eng. Rodrigo em 06/12/2026 sem
gravar nada no TQS. Só os números ficam aqui.

V1 original (4 cordoalhas, sem acidental, CFREQ = CQPERM): a maior tração no estádio I é 1,442 MPa (x = 3,483 m),
abaixo de α·fctk,inf = 1,5·0,7·0,3·25^(2/3) = 2,693 MPa (17.3.1/17.3.4), logo a seção não fissura e a NBR dá wk = 0.
O V-PRO calcula um wk fictício em toda seção com tração no estádio I (wk1 > 0 onde σ > 0, em baixo no vão e em cima
nos apoios), até 0,0035 mm = 1,8 % do limite de 0,2 mm; wk2 (ATO) = 0 em todas. A conta dele não sai dos arquivos (o
DAT só guarda o wk final; a classe CrackOpeningResult tem acr, rho, sigmaSi, wk1, wk2, wk). Os dois atendem ao ELS-W.
"""
from __future__ import annotations

import numpy as np
import pytest

from estructo.protensao import vpro
from tests.test_vpro_vp7 import _v1_do_tqs

# 0003_VPR.DAT da V1: x (cm), wk1 (mm), σ da fibra mais tracionada na CFREQ (MPa, tração +) e a face dela
V1_VPRO = [
    (15.0, 0.00047, 0.919, "sup"), (98.3, 0.0, -2.693, "inf"), (181.7, 0.0, -0.193, "inf"),
    (265.0, 0.00173, 1.052, "inf"), (348.3, 0.00351, 1.442, "inf"), (431.7, 0.00328, 1.370, "inf"),
    (515.0, 0.00275, 1.236, "inf"), (598.3, 0.00309, 1.324, "inf"), (681.7, 0.00321, 1.378, "inf"),
    (765.0, 0.00155, 0.992, "inf"), (848.3, 0.0, -0.248, "inf"), (931.7, 0.0, -2.748, "inf"),
    (1015.0, 0.00038, 0.856, "sup"),
]
FCTK_INF_15 = 1.5 * 0.7 * 0.3 * 25.0 ** (2.0 / 3.0)        # 2,693 MPa


def test_v1_tensoes_da_frequente_iguais_ao_v_pro():
    """A tração do estádio I que decide se fissura: a 0,10 MPa do V-PRO (P∞ ~1 % menor, D-898)."""
    r = vpro.calcular(_v1_do_tqs())
    for x, _wk, sig, face in V1_VPRO:
        s_sup, s_inf = r.componentes(x, "ELS-F")["sigma"]
        assert (s_inf if face == "inf" else s_sup) == pytest.approx(sig, abs=0.10)


def test_v1_nao_fissura_wk_zero_e_o_v_pro_abaixo_de_2_por_cento_do_limite():
    r = vpro.calcular(_v1_do_tqs())
    w = vpro.els_w(r)
    assert max(sig for _x, _wk, sig, _f in V1_VPRO) < FCTK_INF_15
    assert not w["fissurada_inf"].any() and not w["fissurada_sup"].any()
    assert float(np.max(w["inf"])) == 0.0 and float(np.max(w["sup"])) == 0.0
    wk_vpro = [wk for _x, wk, _s, _f in V1_VPRO]
    assert max(wk_vpro) == pytest.approx(0.00351)
    assert max(wk_vpro) < 0.02 * w["lim"]
    # o V-PRO só dá wk onde há tração no estádio I (abaixo de 1,5·fctk,inf, onde a norma não pede wk)
    assert all((wk > 0.0) == (sig > 0.0) for _x, wk, sig, _f in V1_VPRO)


# Rodada do Eng. Rodrigo em 06/12/2026 00h00 (Cuiabá): o mesmo EST-VPRO com o C1 de 3 cordoalhas (Pi = 447 kN), o resto
# igual (os esforços do pórtico não mudam: hiperestático zero). 0003_VPR.DAT: x (cm), wk1 (mm), σ da fibra mais
# tracionada na CFREQ (MPa), face e As,inf de flexão (bottomReinforcementBending, cm²).
V1_3C_VPRO = [
    (15.0, 0.0026634, 1.5912, "sup", 0.0), (98.3, 0.0, -1.9853, "inf", 0.0),
    (181.7, 0.00023952, 0.73757, "inf", 0.0), (265.0, 0.010276, 2.3279, "inf", 0.0),
    (348.3, 0.019525, 3.0870, "inf", 0.064321), (431.7, 0.022056, 3.3115, "inf", 0.52256),
    (515.0, 0.021491, 3.3036, "inf", 0.60539), (598.3, 0.021506, 3.2768, "inf", 0.48936),
    (681.7, 0.018761, 3.0387, "inf", 0.0), (765.0, 0.0097675, 2.2827, "inf", 0.0),
    (848.3, 0.00019775, 0.69668, "inf", 0.0), (1015.0, 0.0023958, 1.5438, "sup", 0.0),
]


def _v1_3_cordoalhas():
    v = _v1_do_tqs()
    for c in v.cabos:
        c.n = 3
    return vpro.calcular(v)


def test_v1_3_cordoalhas_tensoes_e_passiva_iguais_ao_v_pro():
    r = _v1_3_cordoalhas()
    assert float(np.interp(515.0, r.x, r.p0)) == pytest.approx(406.83, rel=0.005)
    for x, _wk, sig, face, as_inf in V1_3C_VPRO:
        s_sup, s_inf = r.componentes(x, "ELS-F")["sigma"]
        assert (s_inf if face == "inf" else s_sup) == pytest.approx(sig, abs=0.05)
        if as_inf > 0.3:
            assert float(np.interp(x, r.x, r.as_inf)) == pytest.approx(as_inf, rel=0.08)
    # x = 3,48 m está no limite (V-PRO MRd = Msd = 112,85 kN·m com 0,064 cm²); a calculadora fecha sem passiva
    assert float(np.interp(348.3, r.x, r.as_inf)) < 0.07


def test_v1_3_cordoalhas_fissura_so_onde_passa_de_1_5_fctk_inf():
    """A calculadora só dá wk onde a tração do estádio I passa de 2,693 MPa (x de 3,48 a 6,82 m, onde o V-PRO tem
    3,04 a 3,31 MPa); o V-PRO dá wk em toda seção tracionada, sem salto na fissuração."""
    r = _v1_3_cordoalhas()
    w = vpro.els_w(r)
    for x, wk_vpro, sig, face, _a in V1_3C_VPRO:
        nosso = float(np.interp(x, r.x, w[face]))
        if sig > FCTK_INF_15:
            assert nosso > 0.0
        else:
            assert nosso == 0.0
            assert wk_vpro < 0.011


def test_v1_3_cordoalhas_wk_a_mao_e_comparado_ao_v_pro():
    """x = 5,15 m. À mão (17.3.3.2, hipóteses da D-899): N = P∞ + N_ELS = 311,79 + 23,71 = 335,50 kN no centroide;
    M = 122,744 + Mp∞; As = máx(ELU 0,65; mínima máx(ρmin − 0,5·ρp; 0,5·ρmin)·Ac = 0,075 %·1500 = 1,125) cm² a d = 45 cm; estádio II com
    αe = 15 → σs; wk1 = φ/(12,5·η1)·σs/Es·3σs/fctm com φ = 10, η1 = 2,25, fctm = 2,565 MPa. Resultado: σs ≈ 207 MPa,
    wk ≈ 0,085 mm, cerca de 4× o 0,0215 mm do V-PRO, os dois abaixo de 0,2 mm (D-1190: mantém a norma)."""
    r = _v1_3_cordoalhas()
    w = vpro.els_w(r)
    i = int(np.argmin(abs(r.x - 515.0)))
    n = r.pinf[i] + r.esforcos["n_els"][i]
    m = r.esforcos["mg_els"][i] + r.mpinf_iso[i] + r.mpinf_hip[i]
    as_ = max(float(r.as_inf[i]), float(r.ato["As_inf"][i]), vpro.as_minima(r))
    assert as_ == pytest.approx(1.125, abs=1e-3)
    _x, s = vpro.sigma_s_estadio_ii(30.0, 50.0, 45.0, as_, float(n), float(m))
    fctm = 0.3 * 25.0 ** (2.0 / 3.0)
    wk1 = 10.0 / (12.5 * 2.25) * s / 210000.0 * 3.0 * s / fctm
    assert s == pytest.approx(207.0, abs=3.0)
    assert w["inf"][i] == pytest.approx(wk1, rel=1e-6)           # o wk1 governa (σs pequeno)
    assert w["inf"][i] == pytest.approx(0.085, abs=0.003)
    assert 3.0 < w["inf"][i] / 0.021491 < 5.0                     # V-PRO
    assert w["inf"].max() < w["lim"]
