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
- Perda progressiva (9.6.3.4.2): rodadas do Eng. Rodrigo no V-PRO em 06/12/2026 (critérios do EST-VPRO alterados um
  de cada vez e devolvidos), P∞ no meio: R0 original 415,714 kN; R1 εcs = 0: 439,312; R2 εcs = φ = 0: 449,353; R3 εcs =
  φ = 0 e relaxação baixa: 510,476 (P0 = 540,239 em todas). As diferenças entre rodadas isolam cada parcela (o que é
  comum às quatro, como o encurtamento elástico, cancela): retração 23,598 kN, fluência 10,041 kN, relaxação RN − RB
  61,122 kN. Elas fecham com o processo simplificado da norma com relaxação NORMAL, σc,p0g com TODA a carga permanente
  (média ao longo do cabo) e αp = Ep/Eci; a retração sai 76 MPa / 1,275 (o denominador da fórmula).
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


def test_tabela_8_4_relaxacao_normal():
    assert pc.psi1000(0.7, "RN") == pytest.approx(0.07)
    assert pc.psi1000(0.75, "RN") == pytest.approx(0.095)
    assert pc.psi1000(0.6, "RN") == pytest.approx(0.035)
    assert pc.psi1000(0.7) == pytest.approx(0.025)               # RB continua o padrão do VigaCalc


def _pinf_meio(**kw):
    r = vpro.calcular(_v1_do_tqs(), vpro.parametros_vpro(**kw))
    return float(np.interp(515.0, r.x, r.pinf))


def test_parcelas_da_perda_progressiva_iguais_as_rodadas_do_v_pro():
    r0, r1 = _pinf_meio(), _pinf_meio(eps_cs=0.0)
    r2, r3 = _pinf_meio(eps_cs=0.0, phi=0.0), _pinf_meio(eps_cs=0.0, phi=0.0, relaxacao="RB")
    assert r1 - r0 == pytest.approx(23.598, rel=0.02)            # retração
    assert r2 - r1 == pytest.approx(10.041, rel=0.03)            # fluência
    assert r3 - r2 == pytest.approx(61.122, rel=0.03)            # relaxação RN − RB


def test_p_infinito_da_v1_a_1_5_por_cento_do_v_pro_e_a_favor_da_seguranca():
    """O V-PRO não desconta de novo o encurtamento elástico no P∞ (P0 − P∞ = 124,525 kN, igual à fórmula sem ele);
    a calculadora desconta, como 9.6.3.4.2 manda (P∞ ≈ 1 % menor, D-898)."""
    p = _pinf_meio()
    assert p == pytest.approx(415.714, rel=0.015)
    assert p <= 415.714


def test_elu_da_v1_com_p_infinito_do_motor():
    r = vpro.calcular(_v1_do_tqs())
    s = r.na_secao(515.0)
    assert s["As_inf"] == 0.0
    assert s["MRd_inf"] == pytest.approx(162.57, rel=0.01)
    assert s["xLN_inf"] == pytest.approx(12.73, rel=0.01)
    # apoio: cabo no centroide, a protensão só comprime (γp = 0,9, hipótese da D-898): a favor da segurança
    a = r.na_secao(15.0)["As_sup"]
    assert 0.795 <= a <= 0.795 * 1.25


def test_els_d_da_v1_perto_do_v_pro_e_a_favor_da_seguranca():
    c = vpro.calcular(_v1_do_tqs()).componentes(515.0, "ELS-D")
    topo, base = c["sigma"]
    assert topo == pytest.approx(-7.0953, rel=0.01)
    assert 1.2363 <= base <= 1.2363 * 1.10                       # tração embaixo: P∞ 1 % menor que o do V-PRO
