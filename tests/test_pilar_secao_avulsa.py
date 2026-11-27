"""U.12f1 — seção avulsa à flexão composta oblíqua (retangular ou circular; barras por número ou por tabela).

Oráculos à mão (NBR 6118:2023 + Emenda 1:2026):
- barra a c + φt + φ/2 da face (18.4.2.2 e 7.4.7.6); na circular, n barras iguais no círculo de raio R − c − φt − φ/2,
  a 1ª em ângulo 0, no sentido anti-horário;
- N máximo resistente (17.2.2, compressão uniforme εc2 = 2 ‰ para fck ≤ 50): N = 0,85·fcd·(Ac − As) + As·Es·εc2
  (o aço a 2 ‰ fica abaixo de εyd = 2,07 ‰; a área das barras sai do concreto);
- N mínimo (tração uniforme de 10 ‰ > εyd): N = −As·fyd.
"""
import math

import pytest

from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, diagrama_nm1r, montar_secao, resumo


def _a(phi_mm):
    return math.pi * (phi_mm / 1000) ** 2 / 4


def test_circular_por_numero_a_mao():
    """R = 25 cm, c = 4,5 cm, φt = 6,3, 13 φ 20, fck 30, γc 1,4. Raio das barras 0,25 − 0,045 − 0,0063 − 0,010 =
    0,1887 m. Ac = π·0,25² = 0,196350 m²; As = 13·3,1416 cm² = 40,841 cm²; 0,85·fcd = 0,85·30/1,4 = 18,2143 MPa;
    Nmáx = 18 214,3·(0,196350 − 0,0040841) + 210 000·0,002·1000·0,0040841 = 3502,0 + 1715,3 = 5217,3 kN;
    Nmín = −0,0040841·500/1,15·1000 = −1775,7 kN."""
    d = DadosSecaoAvulsa(forma="circular", diametro=0.50, cobrimento=0.045, estribo_mm=6.3, bitola_mm=20.0,
                         n_barras=13, fck=30.0)
    s = montar_secao(d)
    assert len(s.barras) == 13
    for k, b in enumerate(s.barras):
        ang = 2 * math.pi * k / 13
        assert (b.x, b.y) == pytest.approx((0.1887 * math.cos(ang), 0.1887 * math.sin(ang)), abs=1e-12)
    assert s.area == pytest.approx(math.pi * 0.25 ** 2, rel=1e-9)
    r = resumo(s)
    a_s = 13 * _a(20)
    assert r.area_aco == pytest.approx(a_s, rel=1e-12)
    n_max = 0.85 * 30 / 1.4 * 1000 * (math.pi * 0.25 ** 2 - a_s) + 210_000 * 0.002 * 1000 * a_s
    assert n_max == pytest.approx(5217.3, abs=0.1)
    assert r.n_max == pytest.approx(n_max, rel=1e-6)
    assert r.n_min == pytest.approx(-a_s * 500 / 1.15 * 1000, rel=1e-6)
    assert r.taxa == pytest.approx(a_s / (math.pi * 0.25 ** 2), rel=1e-9)


def test_retangular_por_numero_e_por_tabela():
    """20 × 50, c = 3, φt = 5, 2 × 4 φ 12,5 (o arranjo do U.10b1). A tabela com as mesmas barras dá a mesma seção."""
    d = DadosSecaoAvulsa(forma="retangular", b=0.20, h=0.50, cobrimento=0.03, estribo_mm=5.0, bitola_mm=12.5,
                         nx=2, ny=4, fck=25.0, gama_c=1.4, fyk=500.0, gama_s=1.15)
    s = montar_secao(d)
    recuo = 0.03 + 0.005 + 0.00625                     # 0,04125
    xs = sorted({round(b.x, 6) for b in s.barras})
    ys = sorted({round(b.y, 6) for b in s.barras})
    assert len(s.barras) == 8 and xs == [-0.05875, 0.05875]
    assert ys == pytest.approx([-(0.25 - recuo), -(0.25 - recuo) / 3, (0.25 - recuo) / 3, 0.25 - recuo], abs=1e-6)
    tab = DadosSecaoAvulsa(forma="retangular", b=0.20, h=0.50, fck=25.0,
                           tabela=tuple((b.x, b.y, b.bitola_mm) for b in s.barras))
    s2 = montar_secao(tab)
    assert [(b.x, b.y, b.bitola_mm) for b in s2.barras] == [(b.x, b.y, b.bitola_mm) for b in s.barras]
    r = resumo(s)
    # Nmáx com fck 25: 0,85·25/1,4 = 15,1786 MPa; As = 8·1,2272 cm²; Ac = 0,10 m²
    a_s = 8 * _a(12.5)
    assert r.n_max == pytest.approx(0.85 * 25 / 1.4 * 1000 * (0.10 - a_s) + 420 * 1000 * a_s, rel=1e-6)


def test_aproveitamento_da_solicitacao():
    """Simetria: o aproveitamento com +Mx e com −Mx é o mesmo; M = 0 dentro dos limites de N dá 0; N acima do Nmáx dá ∞."""
    d = DadosSecaoAvulsa(forma="retangular", b=0.25, h=0.25, bitola_mm=16.0, nx=2, ny=2, fck=30.0)
    s = montar_secao(d)
    r = resumo(s)
    a1 = resumo(s, solicitacao=(500.0, 40.0, 0.0)).aproveitamento
    a2 = resumo(s, solicitacao=(500.0, -40.0, 0.0)).aproveitamento
    assert 0.0 < a1 < math.inf and a1 == pytest.approx(a2, rel=1e-4)
    assert resumo(s, solicitacao=(500.0, 0.0, 0.0)).aproveitamento == 0.0
    assert resumo(s, solicitacao=(r.n_max * 1.01, 0.0, 0.0)).aproveitamento == math.inf
    assert r.aproveitamento is None


def test_dados_invalidos():
    with pytest.raises(ValueError, match="forma"):
        montar_secao(DadosSecaoAvulsa(forma="oval"))
    with pytest.raises(ValueError, match="6 barras"):            # 18.4.2.2: seis barras no mínimo na circular
        montar_secao(DadosSecaoAvulsa(forma="circular", diametro=0.40, n_barras=5))
    with pytest.raises(ValueError, match="fora da seção"):
        montar_secao(DadosSecaoAvulsa(forma="retangular", b=0.20, h=0.20, tabela=((0.12, 0.0, 10.0),)))


def test_diagrama_nm1r_coerente():
    """U.12f2 (15.3.1, Figura 15.1), seção 20 × 50 com 6 φ 16, N = 800 kN, direção x (Mx, altura 50 cm):
    - o fim da curva de ELU (equilíbrio na curvatura última, εcu na borda ou 10 ‰ na barra) é o MRd da superfície de
      ruína em N (outra rotina: plano de ruína por domínio, 17.2.2) — as duas contas têm de dar o mesmo momento;
    - a curva de 2ª ordem tem N/γf3 = 800/1,1 e passa pelo ponto B com M = MRd/γf3; (EI)sec = M_B/(1/r)_B;
    - na origem, M = 0 com 1/r = 0 (momentos em relação ao centroide da seção simétrica);
    - simetria: a direção y (My, altura 20 cm) dá MRd menor que a x (menos braço)."""
    from estructo.concreto.secao.elu import momento_resistente
    d = DadosSecaoAvulsa(forma="retangular", b=0.20, h=0.50, bitola_mm=16.0, nx=2, ny=3, fck=30.0)
    s = montar_secao(d)
    g = diagrama_nm1r(s, 800.0, "x")
    assert g.curva_elu[0] == pytest.approx((0.0, 0.0), abs=1e-6) and g.curva_2a[0] == pytest.approx((0.0, 0.0), abs=1e-6)
    r = momento_resistente(s, 800.0, -math.pi / 2)
    m_rd_sup = -r.mx                                   # direção x da tela: −Mx do núcleo
    assert g.curva_elu[-1][1] == pytest.approx(m_rd_sup, rel=2e-2)
    assert g.m_rd == pytest.approx(m_rd_sup, rel=1e-9)
    rig = g.rigidez
    assert rig.ponto_b.momento == pytest.approx(g.m_rd / 1.1, rel=1e-6)
    assert rig.ei_sec == pytest.approx(rig.ponto_b.momento / rig.curvatura_b, rel=1e-9)
    assert max(m for _, m in g.curva_2a) >= g.m_rd / 1.1
    gy = diagrama_nm1r(s, 800.0, "y")
    assert 0.0 < gy.m_rd < g.m_rd
    with pytest.raises(ValueError, match="direção"):
        diagrama_nm1r(s, 800.0, "z")


def test_tensoes_em_servico_estadio_ii_a_mao():
    """U.12f3 (17.3.3.2, estádio II com αe = 15). Seção 20 × 50 com 3 φ 16 só na face de baixo (y = −0,205 m,
    d = 0,455 m), flexão simples M = 50 kN·m comprimindo o topo (+Mx no núcleo). Estádio II à mão (seção retangular
    com armadura simples, sem concreto tracionado):
    b·x²/2 = αe·As·(d − x) → x; σs = M/[As·(d − x/3)]; σc = 2M/[b·x·(d − x/3)]."""
    from estructo.pilares.secao_avulsa import tensoes_servico
    a_s = 3 * _a(16)
    b, d_ut, m, ae = 0.20, 0.455, 50.0, 15.0
    x = (-ae * a_s + math.sqrt((ae * a_s) ** 2 + 2 * b * ae * a_s * d_ut)) / b
    assert x == pytest.approx(0.1626, abs=2e-4)
    sigma_s = m / (a_s * (d_ut - x / 3)) / 1000          # MPa
    sigma_c = 2 * m / (b * x * (d_ut - x / 3)) / 1000
    assert (sigma_s, sigma_c) == pytest.approx((206.83, 7.67), abs=0.01)   # 50/(6,0319e-4·0,40079); 100/(0,2·0,16264·0,40079)
    s = montar_secao(DadosSecaoAvulsa(forma="retangular", b=0.20, h=0.50, fck=30.0,
                                      tabela=((-0.06, -0.205, 16.0), (0.0, -0.205, 16.0), (0.06, -0.205, 16.0))))
    r = tensoes_servico(s, 0.0, 50.0, 0.0, alfa_e=15.0)   # αe dado à mão; o padrão (Es/Ecs) está no teste abaixo
    assert r.convergiu and not r.escoou
    assert all(v == pytest.approx(-sigma_s, rel=1e-4) for v in r.sigma_barras)    # tração
    assert r.sigma_c_max == pytest.approx(sigma_c, rel=1e-4)
    assert r.plano.e0 + r.plano.phi_x * (0.25 - x) == pytest.approx(0.0, abs=1e-9)   # linha neutra a x do topo


def test_tensoes_em_servico_compressao_centrada():
    """N = 1000 kN centrado na 20 × 50 com 6 φ 16 (seção homogeneizada, toda comprimida): ε = N/(Ec·(Ac − As) + Es·As),
    Ec = Es/15 = 14 000 MPa; σs = Es·ε e σc = Ec·ε."""
    from estructo.pilares.secao_avulsa import tensoes_servico
    s = montar_secao(DadosSecaoAvulsa(forma="retangular", b=0.20, h=0.50, bitola_mm=16.0, nx=2, ny=3, fck=30.0))
    a_s = 6 * _a(16)
    eps = 1000.0 / (14_000e3 * (0.10 - a_s) + 210_000e3 * a_s)
    r = tensoes_servico(s, 1000.0, 0.0, 0.0, alfa_e=15.0)
    assert all(v == pytest.approx(210_000 * eps, rel=1e-6) for v in r.sigma_barras)
    assert r.sigma_c_max == pytest.approx(14_000 * eps, rel=1e-6)


def test_tensoes_em_servico_com_alfa_e_padrao_es_sobre_ecs():
    """D-291 (Eng. Rodrigo, 14/11/2026): sem αe dado, αe = Es/Ecs. À mão para C30, granito (8.2.8):
    Eci = 1,0·5600·√30 = 30 672,46 MPa; αi = 0,8 + 0,2·30/80 = 0,875; Ecs = 26 838,40 MPa;
    αe = 210 000/26 838,40 = 7,8246. Compressão centrada de 1000 kN na 20 × 50 com 6 φ 16:
    ε = N/(Ecs·(Ac − As) + Es·As); σs = Es·ε; σc = Ecs·ε."""
    from estructo.pilares.secao_avulsa import alfa_e_servico, tensoes_servico
    ecs = 0.875 * 5600.0 * math.sqrt(30.0)
    assert ecs == pytest.approx(26_838.40, abs=0.01)
    assert alfa_e_servico(30.0) == pytest.approx(7.8246, abs=1e-4)
    s = montar_secao(DadosSecaoAvulsa(forma="retangular", b=0.20, h=0.50, bitola_mm=16.0, nx=2, ny=3, fck=30.0))
    a_s = 6 * _a(16)
    eps = 1000.0 / (ecs * 1e3 * (0.10 - a_s) + 210_000e3 * a_s)
    r = tensoes_servico(s, 1000.0, 0.0, 0.0)
    assert r.alfa_e == pytest.approx(7.8246, abs=1e-4)
    assert all(v == pytest.approx(210_000 * eps, rel=1e-6) for v in r.sigma_barras)
    assert r.sigma_c_max == pytest.approx(ecs * eps, rel=1e-6)
