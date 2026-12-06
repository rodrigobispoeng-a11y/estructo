"""W.10b (05/12/2026): motor da calculadora de viga protendida com o funcionamento do V-PRO (`estructo/protensao/vpro.py`).

Oráculos à mão (sem o código):
- cúbica de Hermite com inclinações nulas nas pontas: z(t) = z0 + (z1 − z0)·(3t² − 2t³) (V1 do EST-VPRO, conferida
  no V-PRO: pontos (55;25) e (515;8), no meio z = 25 − 17·0,5 = 16,5 cm);
- força na saída do macaco por cordoalha (9.6.1.2.1, pós-tração, RB): σpi = mín(0,80·fptk; 0,88·fpyk) =
  mín(1520; 1504,8) = 1504,8 MPa; ×0,99 cm² = 148,98 kN; só atrito com cabo reto (Σα = 0): P(x) = Pi·e^(−k·x)
  (9.6.3.3.2.2);
- hiperestático de um cabo reto excêntrico (M1 = −P·e constante) em dois vãos iguais ℓ: a reação redundante no apoio
  central sai de δ0 = M1·(2ℓ)²/(8EI) e δR = R·(2ℓ)³/(48EI) ⇒ Mhip(centro) = R·ℓ/2 = 1,5·P·e (para baixo do centroide,
  M1 < 0 e o hiperestático é positivo); na biapoiada, isostática, Mhip = 0;
- tensões: σ = −P/A ± M/W (compressão negativa; M positivo traciona embaixo);
- cortante (17.4.2.2), C25, bw = 30, d = 45 cm: fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa, Vc0 = 0,6·fctd·bw·d =
  103,9 kN (o V-PRO dá 10,39 tf na V1); VRd2 = 0,27·(1 − 25/250)·(25/1,4)·bw·d = 585,8 kN (V-PRO: 58,58 tf);
- biapoiada com carga uniforme: M(x) = Mmáx·4t(1 − t) e V = 4·Mmáx/ℓ nos apoios.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.protensao import vpro
from estructo.protensao.vigacalc import esforcos as ef
from estructo.vigas import flexao as fx


def _v1(mg=100.0, mq=20.0):
    return vpro.viga_avulsa("V1", 1000.0, 30.0, 30.0, 30.0, 50.0, 25.0, mg, mq)


def test_cabo_padrao_e_secoes_iguais_ao_v_pro_na_v1():
    v = _v1()
    assert [(p.x, p.z, p.theta) for p in v.cabos[0].elevacao] == [
        (5.0, 25.0, 0.0), (55.0, 25.0, 0.0), (515.0, 8.0, 0.0), (975.0, 25.0, 0.0), (1025.0, 25.0, 0.0)]
    assert v.secoes == pytest.approx([15.0 + 1000.0 * i / 12 for i in range(13)], abs=0.05)
    assert v.comprimento == 1030.0 and v.eixos == [15.0, 1015.0]


def test_hermite_pelos_pontos():
    c = _v1().cabos[0]
    assert c.z(285.0) == pytest.approx(16.5)
    t = 0.25
    assert c.z(55.0 + 460.0 * t) == pytest.approx(25.0 - 17.0 * (3 * t * t - 2 * t ** 3))
    assert c.z(30.0) == pytest.approx(25.0)                     # trecho reto da ancoragem


def test_esforcos_da_avulsa_parabola_e_reta():
    v = _v1(mg=100.0, mq=20.0)
    assert np.interp(515.0, v.x, v.mg) == pytest.approx(100.0)
    assert np.interp(15.0 + 250.0, v.x, v.mg) == pytest.approx(100.0 * 4 * 0.25 * 0.75)
    assert np.interp(15.0, v.x, v.vg) == pytest.approx(4 * 100.0 / 10.0)
    # peso próprio: 25 kN/m³·0,15 m² = 3,75 kN/m; 3,75·10²/8 = 46,875 kN·m
    assert np.interp(515.0, v.x, v.mpp) == pytest.approx(46.875, rel=1e-3)


def test_so_atrito_cabo_reto_no_centroide():
    v = _v1()
    v.cabos = [vpro.Cabo("C1", 1, elevacao=[vpro.Ponto(5.0, 25.0), vpro.Ponto(1025.0, 25.0)])]
    par = vpro.parametros_vpro(encunhamento=0.0, mu=0.05, k=0.002)
    r = vpro.calcular(v, par)
    pi = min(0.80 * 1900.0, 0.88 * 1710.0) * 0.99 / 10.0
    assert pi == pytest.approx(148.9752)
    pd = r.perdas_cabos["C1"]
    assert pd.p_atrito[-1] == pytest.approx(pi * math.exp(-0.002 * 10.2), rel=1e-6)
    assert pd.p_0[-1] == pytest.approx(pd.p_atrito[-1])        # uma cordoalha: sem encurtamento sucessivo
    assert r.na_secao(515.0)["ep"] == pytest.approx(0.0, abs=1e-9)


def test_ep_e_tensoes_de_servico_a_mao():
    v = _v1(mg=100.0, mq=20.0)
    r = vpro.calcular(v)
    s = r.na_secao(515.0)
    assert s["ep"] == pytest.approx(17.0)
    P, mp = s["Pinf"], s["MPinf"] + s["MPinf_hip"]
    assert s["MPinf"] == pytest.approx(-P * 0.17)
    A, W = 30.0 * 50.0, 30.0 * 50.0 ** 2 / 6.0               # cm², cm³
    for res, psi in (("ELS-D", r.par.psi2), ("ELS-F", r.par.psi1)):
        m = 100.0 + psi * 20.0 + mp                             # kN·m
        topo = -P / A * 10.0 - m * 100.0 / W * 10.0
        fundo = -P / A * 10.0 + m * 100.0 / W * 10.0
        assert s[res]["sigma_s_min"] == pytest.approx(topo, rel=1e-6)
        assert s[res]["sigma_i_max"] == pytest.approx(fundo, rel=1e-6)


def test_ato_com_gama_p_e_peso_proprio():
    r = vpro.calcular(_v1())
    s = r.na_secao(515.0)
    gp0 = 1.1 * s["P0"]
    m = 1.1 * s["MP0"] + 46.875
    A, W = 1500.0, 30.0 * 2500.0 / 6.0
    assert s["ATO"]["gP0"] == pytest.approx(gp0)
    assert s["ATO"]["sigma_i"] == pytest.approx(-gp0 / A * 10.0 + m * 100.0 / W * 10.0, rel=1e-3)
    assert s["ATO"]["sigma_s"] == pytest.approx(-gp0 / A * 10.0 - m * 100.0 / W * 10.0, rel=1e-3)
    # Rtd = área do triângulo tracionado no topo × bw (estádio I); As = Rtd/σs (250 MPa)
    si, ss = s["ATO"]["sigma_i"], s["ATO"]["sigma_s"]
    if ss > 0:
        prof = 50.0 * ss / (ss - si)
        rtd = 0.5 * ss * prof * 30.0 / 10.0                    # kN
        assert s["ATO"]["As_sup"] == pytest.approx(rtd / 25.0, rel=1e-2)


def test_hiperestatico_isostatica_zero_e_dois_vaos_1_5_P_e():
    assert np.max(np.abs(vpro.calcular(_v1()).mpinf_hip)) < 1e-3
    sec = fx.secao(30.0, 60.0)
    m = ef.Modelo([ef.Tramo(8.0, 0.0, 0.0), ef.Tramo(8.0, 0.0, 0.0)], (ef.SIMPLES, ef.SIMPLES), [], [])
    comp = 1630.0
    xs = np.linspace(0.0, comp, 327)
    zero = np.zeros(len(xs))
    v = vpro.VigaVPro("V2", comp, [(0.0, 30.0), (800.0, 830.0), (1600.0, 1630.0)], sec, 30.0, m, xs, zero, zero,
                      zero, zero, zero)
    v.cabos = [vpro.Cabo("C1", 2, elevacao=[vpro.Ponto(5.0, 10.0), vpro.Ponto(1625.0, 10.0)])]
    v.secoes = v.secoes_padrao()
    par = vpro.parametros_vpro(encunhamento=0.0, mu=0.0, k=0.0)
    r = vpro.calcular(v, par)
    s = r.na_secao(815.0)
    e = (30.0 - 10.0) / 100.0
    assert s["MPinf_hip"] == pytest.approx(1.5 * s["Pinf"] * e, rel=2e-3)
    assert r.na_secao(15.0)["MPinf_hip"] == pytest.approx(0.0, abs=1e-2 * s["Pinf"] * e)


def test_cortante_vc0_e_vrd2_da_v1_a_mao():
    s = vpro.calcular(_v1()).na_secao(15.0)
    fctd = 0.7 * 0.3 * 25.0 ** (2.0 / 3.0) / 1.4
    assert s["CORT"]["vc0"] == pytest.approx(0.6 * fctd * 300.0 * 450.0 / 1000.0, rel=1e-3)
    assert s["CORT"]["vc0"] / 10.0 == pytest.approx(10.39, abs=0.01)          # V-PRO, V1
    assert s["CORT"]["vrd2"] == pytest.approx(0.27 * 0.9 * 25.0 / 1.4 * 300.0 * 450.0 / 1000.0, rel=1e-6)
    assert s["CORT"]["vrd2"] / 10.0 == pytest.approx(58.58, abs=0.01)


def test_grips_a_cada_doze_avos_do_vao_e_traçado_suave():
    v = _v1()
    g = vpro.grips(v)
    assert len(g) == 11 and g[0] == pytest.approx(15.0 + 1000.0 / 12) and g[5] == pytest.approx(515.0)
    c = vpro.com_grips(v.cabos[0], v)
    assert vpro.raio_minimo(c) >= vpro.R_MIN_PADRAO
    # θ nulo nos pontos extremos de z (ponto baixo) e nas ancoragens
    baixo = next(p for p in c.elevacao if abs(p.x - 515.0) < 1e-6)
    assert baixo.theta == pytest.approx(0.0) and c.elevacao[0].theta == 0.0


def test_arrasto_respeita_cobrimento_e_raio_minimo():
    v = _v1()
    x = vpro.grips(v)[5]
    d = vpro.arrastar_grip(v.cabos[0], v, x, -10.0, r_min=100.0)      # pedido abaixo da viga
    assert d.z(x) == pytest.approx(4.0)
    zs = np.array([d.z(xx) for xx in np.arange(5.0, 1025.0, 1.0)])
    assert zs.min() >= 4.0 - 1e-9 and zs.max() <= 46.0 + 1e-9         # nunca fora da viga
    d = vpro.arrastar_grip(v.cabos[0], v, vpro.grips(v)[0], 4.0)      # perto da ancoragem: raio limita
    assert vpro.raio_minimo(d) >= vpro.R_MIN_PADRAO - 1e-3
    assert d.z(vpro.grips(v)[0]) > 4.0
    d = vpro.arrastar_grip(v.cabos[0], v, x, 10.0, cobrimento=12.0)
    assert d.z(x) == pytest.approx(12.0)
    with pytest.raises(vpro.ErroVPro):
        vpro.arrastar_grip(v.cabos[0], v, 333.0, 10.0)


def test_entradas_invalidas():
    with pytest.raises(vpro.ErroVPro):
        vpro.viga_avulsa("V", 0.0, 30, 30, 30, 50, 25, 10, 5)
    v = _v1()
    v.cabos = [vpro.Cabo("C1", 2, elevacao=[vpro.Ponto(5.0, 60.0), vpro.Ponto(1025.0, 25.0)])]
    with pytest.raises(vpro.ErroVPro):
        vpro.calcular(v)


def test_viga_marcada_no_modelador_puxa_geometria_e_esforcos_do_global():
    """Pedido do Eng. Rodrigo (05/12/2026 18h28): a geometria é a do modelador e os esforços os do processamento
    global. Viga 25×70, pilares 30×30 nos eixos x = 0 e 10 m, g = 25 kN/m e q = 10 kN/m: da face externa do P1 à do
    P2 são 10,30 m; apoios (0; 30) e (1000; 1030) cm. Os momentos da grelha têm o engastamento elástico dos pilares,
    mas a estática do vão vale sempre: M(meio) − [M(eixo 1) + M(eixo 2)]/2 = g·ℓ²/8 = 312,5 kN·m e q·ℓ²/8 = 125."""
    from test_protensao_w1_processamento import _caso
    from estructo.protensao import processamento as pp
    from estructo.vigas import processamento as pr
    proj, ed, ter, v = _caso()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    viga = vpro.viga_do_modelo(vp.entrada, vp.protensao)
    assert viga.origem == "modelo" and viga.comprimento == pytest.approx(1030.0)
    assert viga.apoios == [pytest.approx((0.0, 30.0)), pytest.approx((1000.0, 1030.0))]
    assert (viga.secao.bw, viga.secao.h) == (25.0, 70.0)
    for serie, alvo in ((viga.mg, 312.5), (viga.mq, 125.0)):
        def m(x):
            return float(np.interp(x, viga.x, serie))
        assert m(515.0) - 0.5 * (m(15.0) + m(1015.0)) == pytest.approx(alvo, rel=0.01)
    r = vpro.calcular(viga)
    assert r.na_secao(515.0)["Pinf"] > 0


def test_quadro_de_tensoes_soma_as_parcelas():
    """Quadro «Tensão = P/Ac + Mp/W + Ms/W» do V-PRO (captura 10): a soma das parcelas é a tensão de cada fibra."""
    r = vpro.calcular(_v1())
    for res in ("ELS-D", "ELS-F", "ELS-ATO"):
        c = r.componentes(515.0, res)
        for i in (0, 1):
            assert c["sigma"][i] == pytest.approx(c["P/Ac"] + c["Mp/W"][i] + c["Ms/W"][i])
    c = r.componentes(515.0, "ELS-D")
    assert c["sigma"][1] == pytest.approx(r.na_secao(515.0)["ELS-D"]["sigma_i_max"])
    assert c["Ac"] == pytest.approx(0.15) and c["Wi"] == pytest.approx(0.0125)       # V-PRO: 0,15 m² e 0,0125 m³


def test_botao_da_passiva_arma_com_o_as_da_calculadora():
    """VP.5: o As da calculadora vira M_eq e passa pelo dimensionamento e pela armação das vigas do Estructo; a área
    pedida no meio do vão é a da calculadora (flexão simples, bloco retangular: Md = As·fyd·(d − 0,4·x) com
    0,85·fcd·0,8·x·bw = As·fyd) e as barras a cobrem."""
    from estructo.vigas import armacao as am
    r = vpro.calcular(_v1(mg=140.0, mq=60.0))
    alvo = float(np.interp(515.0, r.x, r.as_inf))
    assert alvo > 1.0
    dim, arm = vpro.detalhar_passiva(r)
    s_meio = r.viga.s_inicio + 5.15
    sf = min((f for f in dim.flexao if f.md > 0), key=lambda f: abs(f.s - s_meio))
    assert sf.resultado.as_calc == pytest.approx(alvo, rel=0.03)
    assert am.cobertura(arm.barras, dim) == []
    assert dim.flexao[0].resultado.as_min == pytest.approx(vpro.as_minima(r))


def test_ep_nas_13_secoes_igual_a_tabela_do_v_pro_na_v1():
    """Tabela «Força de protensão» do V-PRO (captura 16), V1: ep = 0,0; 0,4; 3,2; 7,4; 11,9; 15,5; 17,0 cm nas seções
    dos doze avos (Hermite à mão: 17·(3t² − 2t³), t = (x − 55)/460)."""
    r = vpro.calcular(_v1())
    eps = [round(s["ep"], 1) for s in r.secoes]
    assert eps == [0.0, 0.4, 3.2, 7.4, 11.9, 15.5, 17.0, 15.5, 11.9, 7.4, 3.2, 0.4, 0.0]
