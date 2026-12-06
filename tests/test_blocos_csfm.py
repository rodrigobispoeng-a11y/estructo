"""Q.5h1: núcleo 2D do CSFM contra o livro de referência e cálculos à mão.

Livro: KAUFMANN, W. et al. *Compatible Stress Field Design of Structural Concrete: Principles and Validation*. ETH
Zurich / IDEA StatiCa, 2020 (o PDF fica fora do git; aqui só números de equação, de seção e de tabela).

Oráculos:
- seção 4.2 (tirante uniaxial), Tabelas 4.1 e 4.2 e tabela de espaçamento de fissuras da Fig. 4.2: srm do TCM =
  233 mm (Ø18, ρef 1,28 %) e 189 mm (Ø22, ρef 1,91 %), sem coeficientes de segurança; ρcr «≈ 0,6 %» (texto da eq. 3.5)
  e o ensaio 1 (ρ 0,39 %) abaixo de ρcr;
- seção 4.3 (compressão uniaxial), Tabelas 4.4 e 4.5: parede de 0,5 m de espessura, C30/37, γc = 1,5 (EN 1992-1-1,
  αcc = 1,0), carga última 10 000 kN/m (EN 1992-1-1; o CSFM do livro dá 9 939, 0,6 % abaixo);
- eq. 3.1 (ηfc) e eq. 3.3 (TCM) à mão.
O ensaio 2 da Tabela 4.2 (Ø14, ρef 0,88 %) não entra: com o ρef impresso, λ·sr0 dá 264 mm e o livro lista 260 (o ρef
da tabela está arredondado); os ensaios 3 e 4 fecham a 1 mm.
"""
import math

import numpy as np
import pytest

from estructo.fundacoes.blocos import csfm as cs

ACO_41 = cs.Aco(fyk=500.0, ftk=540.0, eps_uk=0.05, Es=200000.0, gama_s=1.0, lam=0.67)   # Tabela 4.1, sem γ
FCT_41 = 2.9                                                                           # Tabela 4.1 (τb0 = 2·fct)
EC_41 = 32800.0


def test_eta_fc_eq_3_1():
    assert cs.eta_fc(30.0) == 1.0
    assert cs.eta_fc(25.0) == 1.0
    assert cs.eta_fc(60.0) == pytest.approx(0.5 ** (1 / 3))        # (30/60)^(1/3) = 0,7937
    assert cs.eta_fc(90.0) == pytest.approx(0.6934, abs=1e-4)       # (1/3)^(1/3)


def test_kc2_curva_do_livro_d708():
    """D-708 a (decidida 30/11/2026): curva «considered» da Fig. 3.1e. Oráculo: os pontos lidos do gráfico a 400 dpi
    (ε1 → kc2: 2 ‰ 0,895; 3 ‰ 0,808; 4 ‰ 0,738; 5 ‰ 0,685; 6 ‰ 0,636; 8 ‰ 0,603), com a tolerância da leitura (0,01);
    1,0 até 1 ‰ e na compressão biaxial; depois de 8 ‰ a lei do MC2010 sem o limite, 1/(1,2 + 55·ε1), que cruza 0,603
    em ε1 = (1/0,603 − 1,2)/55 = 8,33 ‰. A curva é contínua e não cresce."""
    assert cs.kc2(-0.001) == 1.0
    assert cs.kc2(0.0) == 1.0
    assert cs.kc2(0.001) == 1.0
    for eps1, lido in ((0.002, 0.895), (0.003, 0.808), (0.004, 0.738), (0.005, 0.685), (0.006, 0.636), (0.008, 0.603)):
        assert cs.kc2(eps1) == pytest.approx(lido, abs=0.01)
    assert cs.kc2(0.020) == pytest.approx(1 / 2.3)                  # 1,2 + 55·0,020 = 2,3
    assert cs.kc2(0.0082) == pytest.approx(0.603)                    # 1/(1,2 + 0,451) = 0,6057 > 0,603
    g = np.linspace(0.0, 0.03, 3001)
    k = [cs.kc2(v) for v in g]
    assert all(b <= a + 1e-12 for a, b in zip(k, k[1:]))
    assert max(abs(b - a) for a, b in zip(k, k[1:])) < 0.0015          # maior inclinação: 0,105 por ‰ (1 a 2 ‰)
    e = np.array([-0.001, 0.0, 0.0005, 0.002, 0.004, 0.02])
    _s, k = cs._tensao_concreto_vet(cs.Concreto(30.0), np.full_like(e, 0.01), e)
    assert k == pytest.approx([cs.kc2(v) for v in e])


def test_rho_cr_eq_3_5_cerca_de_0_6():
    """ρcr = 2,9/(500 − (200/32,8 − 1)·2,9) = 2,9/485,22 = 0,598 % («≈ 0,6 %»); ensaio 1 (0,39 %) fica abaixo e o
    ensaio 2 (0,77 %) acima."""
    r = cs.rho_cr(FCT_41, 500.0, 200000.0 / EC_41)
    assert r == pytest.approx(0.005977, abs=2e-6)
    assert 0.0039 < r < 0.0077


@pytest.mark.parametrize("phi_mm, rho, srm_livro", [(18, 0.0128, 233), (22, 0.0191, 189)])
def test_espacamento_de_fissuras_tcm_secao_4_2(phi_mm, rho, srm_livro):
    """srm = λ·sr0 (eq. 3.2). Ø22: 0,67·22·2,9·0,9809/(2·5,8·0,0191) = 0,67·282,45 = 189,2 mm."""
    srm = ACO_41.lam * cs.sr0(phi_mm / 1000, FCT_41, rho) * 1000
    assert srm == pytest.approx(srm_livro, abs=1.0)


def test_tcm_eq_3_3_a_mao():
    """Ø22, ρef 1,91 %: sr/Ø = 0,67·2,9·0,9809/(2·5,8·0,0191) = 0,67·12,8390 = 8,6021 (sr = 189,25 mm).
    Ramo elástico, σsr = 300 MPa: εm = 300/200000 − 5,8·8,6021/200000 = 1,5e-3 − 2,49461e-4 = 1,250539e-3.
    Ramo do escoamento, σsr = 520 MPa: Esh = 40/(0,05 − 0,0025) = 842,105 MPa; Δ = 20;
    Δ²·Ø/(4·Esh·τb1·sr) = 400/(4·842,105·2,9·8,6021) = 4,76030e-3; (1 − Esh·τb0/(Es·τb1)) = 1 − 842,105·2/200000 =
    0,991579 → 4,72021e-3; Δ/Es·τb0/τb1 = 2e-4; εy − τb0·sr/(Es·Ø) = 2,5e-3 − 2,49461e-4 = 2,250539e-3;
    εm = 4,72021e-3 + 2e-4 + 2,250539e-3 = 7,17075e-3."""
    phi, rho = 0.022, 0.0191
    assert cs.eps_m_tcm(300.0, ACO_41, FCT_41, phi, rho) == pytest.approx(1.250539e-3, rel=1e-5)
    assert cs.eps_m_tcm(520.0, ACO_41, FCT_41, phi, rho) == pytest.approx(7.17075e-3, rel=1e-5)


def test_tcm_eq_3_3_continua_nos_dois_limites():
    aco = cs.Aco(fyk=500.0, ftk=700.0, eps_uk=0.05, Es=200000.0, gama_s=1.0)
    phi, rho = 0.010, 0.006
    sr = aco.lam * cs.sr0(phi, FCT_41, rho)
    for s in (aco.fyd, aco.fyd + 2 * FCT_41 * sr / phi):
        a = cs.eps_m_tcm(s - 1e-7, aco, FCT_41, phi, rho)
        b = cs.eps_m_tcm(s + 1e-7, aco, FCT_41, phi, rho)
        assert a == pytest.approx(b, abs=1e-9)


def test_tensao_barra_inverte_o_tcm():
    b = cs.Barra((0, 0), (1, 0), 1e-4, 0.022, 0.0191)
    for s in (100.0, 300.0, 499.0, 520.0):
        e = cs.eps_m_tcm(s, ACO_41, FCT_41, 0.022, 0.0191)
        assert cs.tensao_barra(e, ACO_41, FCT_41, EC_41, b) == pytest.approx(s, abs=1e-6)
    abaixo = cs.Barra((0, 0), (1, 0), 1e-4, 0.010, 0.0039)              # ρ < ρcr: barra nua
    assert cs.tensao_barra(1e-3, ACO_41, FCT_41, EC_41, abaixo) == pytest.approx(200.0)


def test_concreto_parabola_retangulo():
    c = cs.Concreto(30.0, gama_c=1.5, alfa_cc=1.0)
    assert c.fcd == pytest.approx(20.0)
    assert c.tensao(0.001, 0.0) == pytest.approx(20.0 * 0.75)          # 1 − (1 − 0,5)² = 0,75
    assert c.tensao(0.0035, 0.0) == pytest.approx(20.0)
    assert c.tensao(0.01, 0.004) == pytest.approx(20.0 * cs.kc2(0.004))


def _parede_compressao(fck=30.0):
    """Seção 4.3: parede de 1,0 m de largura (carga) × 2,0 m de altura, espessura 0,5 m; Ø16 a cada 50 mm transversais
    à carga; apoio na base, carga distribuída no topo."""
    c = cs.Concreto(fck, gama_c=1.5, alfa_cc=1.0, Ec=EC_41, fctm=FCT_41)
    m = cs.Modelo(np.linspace(0, 1, 11), np.linspace(0, 2, 21), 0.5, c, cs.Aco(gama_s=1.15))
    for y in np.arange(0.025, 2.0, 0.05):
        m.barras.append(cs.Barra((0.0, y), (1.0, y), math.pi * 0.008 ** 2, 0.016))
    for n in m.nos_na_reta(0, 0, 1, 0):
        m.fixos[2 * n + 1] = 0.0
    m.fixos[2 * m.no(0, 0)] = 0.0
    m.carga_distribuida(m.nos_na_reta(0, 2, 1, 2), -1000.0, 1)          # 1 000 kN/m de referência
    return m


def test_compressao_uniaxial_secao_4_3():
    """qu = fcd·t = (30/1,5)·0,5·1000 = 10 000 kN/m (Tabela 4.5). Passos de 1 300 kN/m, que não caem em 10 000, para
    que a busca por bisseção do controle de carga encontre o limite. Tolerância de 1 %: o CSFM do livro fica 0,6 %
    abaixo do valor teórico."""
    r = cs.calcular(_parede_compressao(), passos=10, fator_max=13.0)
    assert r.fator * 1000.0 == pytest.approx(10000.0, rel=0.01)
    assert r.motivo == ""


def test_tirante_com_tcm_rompe_em_as_ftd():
    """Faixa de 0,4 × 2,0 m (t = 0,2 m) com 2 Ø22 verticais (ρef 1,91 %, TCM) presa na base e puxada no topo por
    placas, γs = 1,15: carga última = 2·380,13 mm²·(540/1,15) = 2·380,13·469,57 = 357,0 kN (o concreto não resiste à tração)."""
    c = cs.Concreto(30.0, gama_c=1.5, alfa_cc=1.0, Ec=EC_41, fctm=FCT_41)
    aco = cs.Aco(gama_s=1.15)
    m = cs.Modelo(np.linspace(0, 0.4, 5), np.linspace(0, 2.0, 11), 0.2, c, aco)
    m.material[:, 0] = 1                                                # placas de aço no apoio e na carga, como
    m.material[:, -1] = 1                                               # na Fig. 4.1 (o concreto não puxa a carga)
    a22 = math.pi * 0.011 ** 2
    for x in (0.1, 0.3):
        m.barras.append(cs.Barra((x, 0.0), (x, 2.0), a22, 0.022, 0.0191))
    for n in m.nos_na_reta(0, 0, 0.4, 0):
        m.fixos[2 * n + 1] = 0.0
    m.fixos[2 * m.no(0, 0)] = 0.0
    m.carga_distribuida(m.nos_na_reta(0, 2.0, 0.4, 2.0), 100.0, 1)
    r = cs.calcular(m, passos=10, fator_max=7.0)
    esperado = 2 * a22 * 1000 * 540 / 1.15
    assert esperado == pytest.approx(357.0, abs=0.1)
    assert r.fator * 100.0 == pytest.approx(esperado, rel=0.01)
    assert max(r.sigma_barras) == pytest.approx(540 / 1.15, rel=0.01)


def test_tirante_por_deslocamento_imposto():
    """O mesmo tirante, puxado por deslocamento imposto do topo (controle por deslocamento): a reação máxima é a mesma
    carga última As·ftd = 357,0 kN e, depois do patamar, a reação fica no patamar (não há colapso antes do fator
    máximo)."""
    c = cs.Concreto(30.0, gama_c=1.5, alfa_cc=1.0, Ec=EC_41, fctm=FCT_41)
    m = cs.Modelo(np.linspace(0, 0.4, 5), np.linspace(0, 2.0, 11), 0.2, c, cs.Aco(gama_s=1.15))
    m.material[:, 0] = 1
    m.material[:, -1] = 1
    a22 = math.pi * 0.011 ** 2
    for x in (0.1, 0.3):
        m.barras.append(cs.Barra((x, 0.0), (x, 2.0), a22, 0.022, 0.0191))
    for n in m.nos_na_reta(0, 0, 0.4, 0):
        m.fixos[2 * n + 1] = 0.0
    m.fixos[2 * m.no(0, 0)] = 0.0
    desl = {2 * n + 1: 0.002 for n in m.nos_na_reta(0, 2.0, 0.4, 2.0)}  # 2 mm por passo; εud = 50 ‰ em 2 m = 100 mm
    r = cs.calcular(m, passos=40, fator_max=40.0, deslocamento=desl, parada=False)
    assert r.reacao_max == pytest.approx(2 * a22 * 1000 * 540 / 1.15, rel=0.01)
    assert r.curva[0][1] > 0
    assert r.motivo == "fator máximo atingido sem colapso"
    assert all(b[1] >= a[1] * (1 - 1e-3) for a, b in zip(r.curva, r.curva[1:]))  # resíduo de 0,1 %
    # D-711: com os critérios de parada do livro (3.6.7, padrão), o cálculo para quando a barra chega a ftd na
    # fissura, com a mesma carga última As·ftd
    rp = cs.calcular(m, passos=40, fator_max=40.0, deslocamento=desl)
    assert rp.motivo == "critério de parada (3.6.7): armadura na resistência ft na fissura"
    assert rp.reacao_max == pytest.approx(2 * a22 * 1000 * 540 / 1.15, rel=0.01)
    assert rp.colapso()


def test_inicio_do_tcm_regularizado_d708():
    """HIPÓTESE D-708 b: reta da origem ao ponto da eq. 3.3 com εm = fct/Ec. Ø22, ρef 1,91 %: σ0 = τb0·sr/Ø =
    5,8·8,6021 = 49,89 MPa; σ1 = 200000·2,9/32800 + 49,89 = 17,68 + 49,89 = 67,57 MPa."""
    s1 = 200000 * 2.9 / 32800 + 5.8 * 8.6021
    assert s1 == pytest.approx(67.57, abs=0.01)
    e_cr = 2.9 / 32800
    assert cs.eps_m_tcm(s1, ACO_41, FCT_41, 0.022, 0.0191, EC_41) == pytest.approx(e_cr, rel=1e-4)
    assert cs.eps_m_tcm(s1 / 2, ACO_41, FCT_41, 0.022, 0.0191, EC_41) == pytest.approx(e_cr / 2, rel=1e-4)
    assert cs.eps_m_tcm(300.0, ACO_41, FCT_41, 0.022, 0.0191, EC_41) == pytest.approx(1.250539e-3, rel=1e-5)


# ---------------------------------------------------------------- Q.5h5: controle pelo deslocamento generalizado
def _padrao(m, linhas):
    """Vetor de forças para P = 1 kN: cada (nós, fração, direção) recebe a fração repartida como `carga_distribuida`."""
    m.cargas[:] = 0.0
    for nos, frac, direcao in linhas:
        m.carga_distribuida(nos, frac, direcao)
    f = m.cargas.copy()
    m.cargas[:] = 0.0
    return f


def test_compressao_uniaxial_por_carga_generalizada():
    """Seção 4.3 de novo, agora com P incógnita e o deslocamento generalizado imposto: o patamar plástico do concreto
    é a mesma qu = 10 000 kN/m × 1 m = 10 000 kN (a 1 %, como o controle de carga), sem colapso antes do fim."""
    m = _parede_compressao()
    m.cargas[:] = 0.0
    f = _padrao(m, [(m.nos_na_reta(0, 2, 1, 2), -1.0, 1)])
    r = cs.calcular(m, passos=20, fator_max=40.0, carga_generalizada=f, desloc_ref=0.0005)
    assert r.reacao_max == pytest.approx(10000.0, rel=0.01)


def test_carga_proporcional_em_dois_tirantes():
    """Duas faixas soltas (0,4 m cada, vão de 0,4 m sem concreto entre elas), presas na base e puxadas no topo com a
    MESMA fração de P (1/2 cada): a faixa A tem 1 Ø22 e a B, 2 Ø22. Com cargas proporcionais, A escoa primeiro e
    limita P: Pu = 2·(a22·ftd) = 2·380,13·469,57 = 357,0 kN (à mão), não a soma das capacidades (535,5 kN), que seria
    a carga com deslocamento igual nas duas placas. No pico, a tensão da barra de A é ftd e a de B, metade disso
    (forças iguais em áreas na razão 1:2)."""
    c = cs.Concreto(30.0, gama_c=1.5, alfa_cc=1.0, Ec=EC_41, fctm=FCT_41)
    m = cs.Modelo(np.linspace(0, 1.2, 13), np.linspace(0, 2.0, 11), 0.2, c, cs.Aco(gama_s=1.15))
    m.material[:, 0] = 1
    m.material[:, -1] = 1
    m.ativo[4:8, :] = False                                             # vão entre as faixas (x de 0,4 a 0,8)
    a22 = math.pi * 0.011 ** 2
    m.barras.append(cs.Barra((0.2, 0.0), (0.2, 2.0), a22, 0.022, 0.0191))
    for x in (0.9, 1.1):
        m.barras.append(cs.Barra((x, 0.0), (x, 2.0), a22, 0.022, 0.0191))
    for x0, x1 in ((0.0, 0.4), (0.8, 1.2)):
        for n in m.nos_na_reta(x0, 0, x1, 0):
            m.fixos[2 * n + 1] = 0.0
        m.fixos[2 * m.no_mais_proximo(x0, 0)] = 0.0
    f = _padrao(m, [(m.nos_na_reta(0, 2.0, 0.4, 2.0), 0.5, 1), (m.nos_na_reta(0.8, 2.0, 1.2, 2.0), 0.5, 1)])
    r = cs.calcular(m, passos=40, fator_max=40.0, carga_generalizada=f, desloc_ref=0.002)
    ftd = 540 / 1.15
    assert 2 * a22 * 1000 * ftd == pytest.approx(357.0, abs=0.1)
    assert r.reacao_max == pytest.approx(2 * a22 * 1000 * ftd, rel=0.01)
    assert r.sigma_barras[0] == pytest.approx(ftd, rel=0.01)
    assert r.sigma_barras[1] == pytest.approx(ftd / 2, rel=0.02)
