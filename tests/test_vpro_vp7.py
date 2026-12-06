"""VP.7 (06/12/2026): calculadora protendida × V-PRO do TQS na V1 do EST-VPRO.

Oráculo: a saída do V-PRO-TQS 26.8 (0003_VPR.DAT da V1, lida em 06/12/2026) e as contas à mão abaixo. Os esforços são
os que o TQS passou ao V-PRO (0003_VPRO.XML): pórtico com engastamento parcial nos pilares, momento negativo nos
apoios, normal de compressão constante; ELU (sem γf) e ELS de pórticos diferentes.

- ELU no meio do vão (17.2.2 com a hipótese do V-PRO, D-898): ativa com a força P∞ = 415,71 kN, sem Δσp; normal
  γf·N = 1,4·35,27 = 49,38 kN no centroide; bloco retangular 0,85·fcd·0,8x, fcd = 25/1,4 = 17,857 MPa, b = 30 cm:
  x = (415,71 + 49,38)/(0,85·1,7857·30·0,8) = 12,76 cm; MRd em torno do centroide = Rc·(25 − 0,4x) + Np·ep =
  465,09·(25 − 5,10)/100 + 415,71·0,17 = 92,54 + 70,67 = 163,2 kN·m. V-PRO: xLN 12,73 cm e MRd 162,57 kN·m (0,4 %).
- Ato (17.2.4.3.2) no meio: γp·P0 = 1,1·540,24 = 594,26 kN, γp·Mp0 = −101,02, normal do PP 9,62 kN, M do PP 27,15:
  σ = −(594,26 + 9,62)/0,15 ∓ (101,02 − 27,15)/0,0125 → topo +1,884 MPa, base −9,936 MPa (V-PRO: 1884,1 e −9935,9
  kN/m²). Tração triangular: yt = h·σt/(σt − σc) = 7,97 cm; Rtd = 0,5·σt·yt·b = 22,52 kN; As = Rtd/(0,5·fyk) = 0,901 cm².
"""
from __future__ import annotations

import numpy as np
import pytest

from estructo.protensao import vpro
from estructo.protensao.vigacalc import protensao_calculo as pc
from estructo.vigas import flexao as fx

# 0003_VPRO.XML da V1 (kN·m e kN), nos 13 pontos x = 15 + 1000·i/12 cm
XS = np.array([15.0 + 1000.0 * i / 12 for i in range(13)])
M_ELU = np.array([-70.9059, -18.8226, 23.791, 56.9349, 80.6091, 94.8137, 99.5489, 94.8137, 80.6091, 56.9349, 23.791,
                  -18.8227, -70.9059])
M_PP = np.array([-19.338, -5.13345, 6.48845, 15.5277, 21.9843, 25.8583, 27.1497, 25.8583, 21.9843, 15.5277, 6.48845,
                 -5.13345, -19.338])
M_ELS = np.array([-47.7109, 4.37235, 46.986, 80.1299, 103.804, 118.009, 122.744, 118.009, 103.804, 80.1299, 46.986,
                  4.37235, -47.7109])
V_ELU = np.array([68.75 - 11.4583 * i for i in range(13)])


def _v1_do_tqs():
    v = vpro.viga_avulsa("V1", 1000.0, 30.0, 30.0, 30.0, 50.0, 25.0, 99.5489, 0.0)
    x = v.x
    v.mg, v.mq = np.interp(x, XS, M_ELU), np.zeros(len(x))
    v.vg, v.vq = np.interp(x, XS, V_ELU), np.zeros(len(x))
    v.mpp = np.interp(x, XS, M_PP)
    v.n, v.n_pp = np.full(len(x), 35.27), np.full(len(x), 9.61909)
    v.mg_els, v.n_els = np.interp(x, XS, M_ELS), np.full(len(x), 23.7103)
    return v


def test_mrd_do_meio_sem_delta_sigma_p_e_com_o_normal_do_portico():
    sp = pc.SecaoProt(fx.secao(30.0, 50.0))
    x, mrd = vpro._mrd(sp, fx.concreto(25.0), vpro.parametros_vpro(), True, 8.0, 415.71, 0.0, 1.4 * 35.27)
    assert x == pytest.approx(12.76, abs=0.02)
    assert mrd == pytest.approx(163.2, abs=0.1)              # à mão
    assert mrd == pytest.approx(162.57, rel=0.005)           # V-PRO
    assert x == pytest.approx(12.73, rel=0.005)


def test_ato_da_v1_com_o_normal_do_peso_proprio_igual_ao_v_pro():
    r = vpro.calcular(_v1_do_tqs())
    a = r.na_secao(515.0)["ATO"]
    assert a["sigma_s"] == pytest.approx(1.8841, rel=0.02)
    assert a["sigma_i"] == pytest.approx(-9.9359, rel=0.01)
    assert a["Rtd"] == pytest.approx(22.52, rel=0.02)
    assert a["As_sup"] == pytest.approx(0.901, rel=0.02)
    assert a["As_inf"] == 0.0
    # nos apoios (x = 15) tudo comprimido: V-PRO σ = −2,444 (topo) e −5,538 MPa (base), sem armadura
    a0 = r.na_secao(15.0)["ATO"]
    assert a0["Rtd"] == 0.0 and a0["sigma_s"] == pytest.approx(-2.444, rel=0.02)
    assert a0["sigma_i"] == pytest.approx(-5.538, rel=0.02)


def test_els_soma_o_normal_do_portico_e_usa_os_esforcos_do_els():
    """σ = −(P∞ + N)/A ± (Ms + Mp)/W com o M e o N do pórtico do ELS (fórmula conferida no 0003_VPR.DAT da V1)."""
    r = vpro.calcular(_v1_do_tqs())
    c = r.componentes(515.0, "ELS-D")
    p = float(np.interp(515.0, r.x, r.pinf))
    mp = float(np.interp(515.0, r.x, r.mpinf_iso))
    assert c["Ms"] == pytest.approx(122.744)
    assert c["Ns"] == pytest.approx(-23.7103)
    assert c["sigma"][1] == pytest.approx(-(p + 23.7103) / 0.15 / 1000 + (122.744 + mp) / 0.0125 / 1000)


def test_tabelas_de_flexao_por_face_como_o_v_pro():
    """Cada tabela (As,inf e As,sup) mostra só o Msd que traciona a sua face (0 no resto, V-PRO: 0 em 15 e 98,3 cm na
    As,inf; 99,27 kN·m no apoio na As,sup = 1,4·70,906) e o seu xLN e MRd."""
    s0 = vpro.calcular(_v1_do_tqs()).na_secao(15.0)
    assert s0["Msd_inf"] == 0.0
    assert s0["Msd_sup"] == pytest.approx(1.4 * 70.9059)
    assert s0["MRd_sup"] == pytest.approx(s0["Msd_sup"], rel=1e-3)      # a passiva dimensionada leva o MRd ao Msd
