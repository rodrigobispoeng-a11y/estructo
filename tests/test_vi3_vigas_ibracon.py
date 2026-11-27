"""VI.3a — vigas, camada C3 do plano de validação independente: flexão simples, força cortante e torção do motor de
vigas (`estructo.vigas.flexao`, `cortante`, `torcao`) contra os exemplos resolvidos do IBRACON, que passa a ser a
fonte A ao lado do Bastos (classe C) usado no V.2/V.3.

Fonte (cópia de trabalho na pasta privada do projeto, nunca no repositório):
- [IB1] IBRACON/ABECE, *Estruturas de concreto armado*, v. 1, 1ª ed., São Paulo: IBRACON, 2022 (eds. A. E. Kimura,
  G. A. Parsekian, L. C. de Almeida, S. H. C. Santos, T. N. Bittencourt). Escrito pela NBR 6118:2014; nos dispositivos
  usados aqui (17.2.2, 17.2.4, 17.4.2.2, 17.4.2.3, 17.5.1, 17.7.2.2, 17.3.5.2.1) a NBR 6118:2023 com a Emenda 1:2026
  não muda as fórmulas para concretos até C50 nem o bloco retangular com αc, λ e ηc de C55 a C90.
  - cap. B07 (flexão normal simples): exemplo 1 (p. 438 a 441), exemplo 2, C70 (p. 442 a 444), exemplo 3, armadura
    dupla (p. 446 e 447), exemplo 4, momento resistente (p. 450 a 452), exemplo 5, seção T (p. 457 a 460);
  - cap. B08 (força cortante): exemplos 1 a 4 (p. 565 em diante), modelos I e II;
  - cap. B09 (torção): exemplos 1 (p. 636 a 639), 2 (p. 639 a 641) e 3 (viga VA 35/50 com T, V e M, p. 642 a 646).

Divergências do livro (D-664, classificadas antes de escrever as asserções; o teste segue a norma e a aritmética):
- B07 ex. 5, apoio B: o livro soma 5,6 + 10,6 e imprime 15,3 cm² (cópia do resultado do vão); a soma é 16,2 cm², e a
  figura 7.43 do próprio livro (x = 19,05 cm, Rc = 705,49 kN) confirma 16,2.
- B09 ex. 1: o livro escreve TRd2 = 75,12 kN·m sem o sen 2θ da 17.5.1.5 (θ = 41,54°, sen 2θ = 0,9927); com o fator,
  74,57 kN·m. O livro adota he = 8,5 cm com c1 = 4,26 cm (2·c1 = 8,52): aqui c1 = 4,25 cm, para he = 2·c1 = 8,5 cm.
- B09 ex. 3: TRd2 = 77,09 kN·m e a90 = 6,04 cm²/m impressos na p. 645 são cópia do exemplo 2 (Ae = 1066); com
  Ae = 1052,6 cm² e he = 9,2 cm saem 77,82 kN·m e 6,73 cm²/m, e o próprio livro usa 6,73 no detalhamento (p. 646).
- B07 ex. 2: Md com x = 0,35d = 352,96 kN·m usa o coeficiente 0,175 arredondado (exato 0,17446): 351,79 kN·m.
- B07 ex. 5, vão: As = 15,3 cm² impresso truncado; a expressão do livro dá 15,36 cm² (fig. 7.42: x = 9,16 cm).
- B09 ex. 2: «Asl = 8,095 cm²/m» é a área total asl·ue (cm²), não por metro.

Tolerâncias fixadas antes de rodar (não mudam para o código passar): x 0,05 cm; armaduras 0,02 cm² (duas casas do
livro); momentos 0,3 kN·m (o livro arredonda x e as tensões no meio da conta); tensões no aço 0,1 kN/cm²; forças
cortantes 0,3 kN (o livro arredonda fctd para 2 casas em MPa); taxas de estribo 2e-4 cm²/cm; espaçamentos 0,1 cm;
torção 0,05 kN·m e 0,01 cm² contra a conta à mão.

Unidades do motor: cm, kN, kN/cm², kN·cm. O motor de flexão recebe Mk e majora por γf = 1,4 (Mk = Md/1,4 aqui).
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import cortante as cort
from estructo.vigas import flexao as flx
from estructo.vigas import torcao as tor

GAMA_F = 1.4
FYD = 50.0 / 1.15                      # kN/cm²


def _dim(bw, h, d_linha, fck, md_knm, **kw):
    """Dimensionamento com o Md de cálculo do livro (kN·m)."""
    return flx.dimensionar(bw, h, d_linha, fck, md_knm * 100.0 / GAMA_F, **kw)


# ------------------------------------------------------------------------------------------------ B07: flexão


@pytest.mark.parametrize(("md", "x_livro", "dominio", "as_livro"), [
    (40.0, 7.10, "2", 2.77),
    (70.0, 13.45, "3", 5.26),
])
def test_b07_ex1_retangular_armadura_simples(md, x_livro, dominio, as_livro):
    """[IB1] B07 ex. 1 (p. 438 a 440): 14 × 40, d = 36, C25, CA-50.
    Conta à mão (17.2.2, bloco 0,8x com 0,85·fcd): Md = 0,85·fcd·b·0,8x·(d − 0,4x); com Md = 40 kN·m,
    0,85·1,786·14·0,8·x·(36 − 0,4x) = 4000 → x = 7,10 cm; As = 0,85·1,786·14·0,8·7,10/43,48 = 2,77 cm²."""
    r = _dim(14, 40, 4, 25, md)
    assert not r.armadura_dupla
    assert r.x == pytest.approx(x_livro, abs=0.05)
    assert r.dominio == dominio
    assert r.as_calc == pytest.approx(as_livro, abs=0.02)


def test_b07_ex1_limites_de_dominio_e_dominio_4():
    """[IB1] B07 ex. 1: x23 = 0,259d = 9,33 cm, x34 = 0,628d = 22,62 cm; εsd = 5,87 ‰ com Md = 70 kN·m. Com
    Md = 117 kN·m a armadura simples daria x = 27,55 cm > x34 (domínio 4, p. 441): o motor não aceita (x/d ≤ 0,45 da
    14.6.4.3) e passa à armadura dupla do ex. 3."""
    r = _dim(14, 40, 4, 25, 70.0)
    assert r.x23 * r.d == pytest.approx(9.33, abs=0.05)
    assert r.x34 * r.d == pytest.approx(22.62, abs=0.05)
    assert r.eps_s * 1e3 == pytest.approx(5.87, abs=0.01)
    r = _dim(14, 40, 4, 25, 117.0)
    assert r.x_simples == pytest.approx(27.55, abs=0.05)
    assert r.x_simples > r.x34 * r.d
    assert r.armadura_dupla


def test_b07_ex3_armadura_dupla():
    """[IB1] B07 ex. 3 (p. 446 e 447): mesma seção, Md = 117 kN·m, x = 0,45d = 16,20 cm, d′ = 4 cm.
    Conta à mão: Mcd = 0,68·1,786·14·16,2·(36 − 0,4·16,2) = 8130 kN·cm; ΔM = 11700 − 8130 = 3570;
    ε′sd = 3,5 ‰·(16,2 − 4)/16,2 = 2,64 ‰ (escoa: 2,07 ‰); As = 8130/(43,48·(36 − 6,48)) + 3570/(43,48·32) = 8,90 cm²;
    A′s = 3570/(43,48·32) = 2,57 cm²."""
    r = _dim(14, 40, 4, 25, 117.0)
    assert r.x == pytest.approx(16.20, abs=0.05)
    assert r.m_lim / 100 == pytest.approx(81.30, abs=0.3)
    assert r.dm / 100 == pytest.approx(35.70, abs=0.3)
    assert r.eps_s_comp * 1e3 == pytest.approx(2.64, abs=0.01)
    assert r.as_calc == pytest.approx(8.90, abs=0.02)
    assert r.as_comp == pytest.approx(2.57, abs=0.02)


def test_b07_ex2_c70_parametros_e_momento_limite():
    """[IB1] B07 ex. 2 (p. 442 a 444): C70 pelo 8.2.10.1 e 17.2.2: εcu = 2,6 + 35·(0,2)^4 = 2,656 ‰,
    αc = 0,85·(1 − 20/200) = 0,765, λ = 0,8 − 20/400 = 0,75, ηc = (40/70)^(1/3) = 0,83; x23/d = 0,210,
    x34/d = 0,562; seção 24 × 50, d = 45, momento com x = 0,35d (14.6.4.3).
    Conta à mão sem arredondar: Md = αc·ηc·fcd·b·λ·0,35d·(d − λ/2·0,35d) = k·b·d²·fcd·ηc com
    k = 0,765·0,75·0,35·(1 − 0,375·0,35) = 0,17446 → 351,79 kN·m. O livro arredonda k para 0,175 e imprime
    352,96 kN·m (D-664): a diferença (0,3 %) é só esse arredondamento."""
    c = flx.concreto(70)
    assert c.eps_cu * 1e3 == pytest.approx(2.656, abs=1e-3)
    assert c.alpha_c == pytest.approx(0.765, abs=1e-3)
    assert c.lam == pytest.approx(0.75, abs=1e-3)
    assert c.eta_c == pytest.approx(0.83, abs=1e-2)
    x23, x34 = flx.limites_dominio(c, flx.aco(500))
    assert x23 == pytest.approx(0.210, abs=1e-3)
    assert x34 == pytest.approx(0.562, abs=1e-3)
    assert c.xd_lim == pytest.approx(0.35)
    k = 0.765 * 0.75 * 0.35 * (1 - 0.375 * 0.35)
    m_mao = k * 24 * 45 ** 2 * 7.0 / 1.4 * (40 / 70) ** (1 / 3) / 100
    assert m_mao == pytest.approx(351.79, abs=0.05)
    assert 352.96 * k / 0.175 == pytest.approx(k * 24 * 45 ** 2 * 7.0 / 1.4 * 0.83 / 100, abs=0.05)
    r = _dim(24, 50, 5, 70, m_mao)
    assert r.x_d_simples == pytest.approx(0.35, abs=1e-4)


def test_b07_ex2_c70_momento_resistente():
    """[IB1] B07 ex. 2: As = 20 cm² na mesma seção: x = 15,2 cm, MRd = 341,9 kN·m."""
    v = flx.verificar(flx.secao(24, 50), [flx.Camada(20.0, 45.0)], flx.concreto(70), flx.aco(500))
    assert v.x == pytest.approx(15.2, abs=0.05)
    assert v.mrd / 100 == pytest.approx(341.9, abs=0.3)


def test_b07_ex4_momento_resistente_simples_e_duplo():
    """[IB1] B07 ex. 4 (p. 450 a 452): 14 × 50, d = 45, C20.
    Só As = 6,0 cm²: 0,68·1,429·14·x = 6·43,48 → x = 19,2 cm; MRd = 260,9·(45 − 7,68) = 97,4 kN·m.
    Com A′s = 3,75 cm² a d′ = 4 cm: x = 9,75 cm (domínio 2), σ′sd = 34,26 kN/cm², MRd = 107,2 kN·m."""
    c20, a = flx.concreto(20), flx.aco(500)
    v = flx.verificar(flx.secao(14, 50), [flx.Camada(6.0, 45.0)], c20, a)
    assert v.x == pytest.approx(19.2, abs=0.05)
    assert v.mrd / 100 == pytest.approx(97.4, abs=0.3)
    v = flx.verificar(flx.secao(14, 50), [flx.Camada(6.0, 45.0), flx.Camada(3.75, 4.0)], c20, a)
    assert v.x == pytest.approx(9.75, abs=0.05)
    assert v.dominio == "2"
    assert v.sigma[1] == pytest.approx(34.26, abs=0.1)
    assert v.mrd / 100 == pytest.approx(107.2, abs=0.3)


def test_b07_ex5_secao_t_no_vao():
    """[IB1] B07 ex. 5 (p. 457 e 458): T com bf = 60, hf = 8, bw = 20, h = 60, d = 54, C25; Msd = 336 kN·m.
    0,8x = 7,3 cm < hf: a mesa comprime retangular 60 × 0,8x; x = 9,16 cm (fig. 7.42, 9,2 no texto);
    As = 33600/(43,48·(54 − 0,4·9,2)) = 15,36 cm² pela expressão do livro, impressa truncada como 15,3 (D-664).
    Conta à mão: 0,85·1,786·60·0,8x·(54 − 0,4x) = 33600 → x = 9,163 cm; As = 72,86·9,163/43,48 = 15,35 cm²."""
    r = _dim(20, 60, 6, 25, 336.0, bf=60, hf=8)
    assert r.x == pytest.approx(9.16, abs=0.05)
    assert r.as_calc == pytest.approx(33600 / (FYD * (54 - 0.4 * 9.2)), abs=0.02)


def test_b07_ex5_secao_t_no_apoio_divergencia_de_soma():
    """[IB1] B07 ex. 5, apoio B (p. 458 e 459): mesa comprimida 40 × 8 (no motor, T com a mesa no lado comprimido),
    Msd = 336 kN·m: 0,8x > hf, x = 19,05 cm (fig. 7.43; 19,1 no texto); abas: 0,85·1,786·(40 − 20)·8 = 242,9 kN, Mfd = 242,9·(54 − 4) = 121,4
    kN·m; As = 12140/(43,48·50) + 21460/(43,48·(54 − 0,4·19,1)) = 5,6 + 10,6 = 16,2 cm² (o livro imprime 15,3, D-664)."""
    r = _dim(20, 60, 6, 25, 336.0, bf=40, hf=8)
    assert r.x == pytest.approx(19.05, abs=0.05)
    assert r.bloco.r_abas * (54 - 4) / 100 == pytest.approx(121.4, abs=0.3)
    assert r.as_calc == pytest.approx(5.6 + 10.6, abs=0.05)


def test_b07_ex5_verificacao_apoio_carga_maxima():
    """[IB1] B07 ex. 5 b (p. 459 e 460): As = 9,45 cm² no apoio B: 9,45·43,48 = 0,68·40·1,786·x → x = 8,5 cm
    (0,8x = 6,8 < hf); MRd = 410,87·(54 − 0,4·8,5) = 207,9 kN·m; Pk = 207,9/(1,4·8) = 18,6 kN."""
    v = flx.verificar(flx.secao(20, 60, 40, 8), [flx.Camada(9.45, 54.0)], flx.concreto(25), flx.aco(500))
    assert v.x == pytest.approx(8.5, abs=0.05)
    assert v.mrd / 100 == pytest.approx(207.9, abs=0.3)
    assert v.mrd / 100 / GAMA_F / 8 == pytest.approx(18.6, abs=0.05)


# ------------------------------------------------------------------------------------------------ B08: cortante


def test_b08_ex1_modelo_i():
    """[IB1] B08 ex. 1: bw = 25, d = 80, C20, VSk = 256 kN → VSd = 358,4 kN, modelo I (17.4.2.2).
    VRd2 = 0,27·(1 − 20/250)·1,429·25·80 = 709,71 kN; fctd = 0,7·0,3·20^(2/3)/1,4 = 1,105 MPa;
    Vc = 0,6·0,1105·25·80 = 132,6 kN; Vsw = 225,8 kN; Asw/s = 225,8/(0,9·80·43,48) = 0,0721 cm²/cm."""
    r = cort.dimensionar(25, 80, flx.concreto(20), 358.4)
    assert r.vrd2 == pytest.approx(709.71, abs=0.3)
    assert cort.fctd(r.conc) * 10 == pytest.approx(1.105, abs=1e-3)
    assert r.vc == pytest.approx(132.6, abs=0.3)
    assert r.vsw == pytest.approx(225.8, abs=0.3)
    assert r.asw_calc == pytest.approx(0.0721, abs=2e-4)


def test_b08_ex2_modelo_ii_theta_30():
    """[IB1] B08 ex. 2: mesma viga, modelo II com θ = 30° (17.4.2.3).
    VRd2 = 0,54·0,92·1,429·25·80·sen²30·cotg30 = 614,63 kN; Vc1 = 132,6·(614,63 − 358,4)/(614,63 − 132,6) = 70,49;
    Vsw = 287,91 kN; Asw/s = 287,91/(0,9·80·43,48·cotg30) = 0,0531 cm²/cm."""
    r = cort.dimensionar(25, 80, flx.concreto(20), 358.4, modelo=cort.MODELO_II, theta=30.0)
    assert r.vrd2 == pytest.approx(614.63, abs=0.3)
    assert r.vc0 == pytest.approx(132.60, abs=0.3)
    assert r.vc == pytest.approx(70.49, abs=0.3)
    assert r.vsw == pytest.approx(287.91, abs=0.3)
    assert r.asw_calc == pytest.approx(0.0531, abs=2e-4)


def test_b08_ex3_armadura_minima_e_reducao_no_apoio():
    """[IB1] B08 ex. 3: ρsw,min = 0,2·2,21/500 (17.4.1.1.1); 2 ramos ø6,3 (0,623 cm²): s ≤ 0,623/(ρ·25) = 28,14 cm;
    smax = 30 cm (VSd ≤ 0,67·VRd2); com c/25: Vsw = 0,623/25·0,9·80·43,48 = 77,89 kN e VRd = 132,6 + 77,89 =
    210,49 kN. A d/2 da face, VSd = 315,5 kN → Asw/s = 0,0584 cm²/cm."""
    c20 = flx.concreto(20)
    r = cort.dimensionar(25, 80, c20, 315.5)
    assert 0.623 / r.asw_min == pytest.approx(28.14, abs=0.1)
    assert r.s_max == pytest.approx(30.0)
    assert cort.capacidade(r, 0.623 / 25) == pytest.approx(210.49, abs=0.3)
    assert r.asw_calc == pytest.approx(0.0584, abs=2e-4)


def test_b08_ex4_c25():
    """[IB1] B08 ex. 4: bw = 20, d = 72, C25: VRd2 = 0,27·0,90·1,786·20·72 = 624,86 kN; fctd = 1,28 MPa,
    Vc = 0,6·0,128·20·72 = 110,6 kN; VSd a d/2 = 264,3 kN → Asw/s = (264,3 − 110,6)/(0,9·72·43,48) = 0,0546;
    smax = 30 cm."""
    c25 = flx.concreto(25)
    r = cort.dimensionar(20, 72, c25, 264.3)
    assert r.vrd2 == pytest.approx(624.86, abs=0.3)
    assert cort.fctd(c25) * 10 == pytest.approx(1.28, abs=0.005)
    assert r.vc == pytest.approx(110.6, abs=0.3)
    assert r.asw_calc == pytest.approx(0.0546, abs=2e-4)
    assert r.s_max == pytest.approx(30.0)


# ------------------------------------------------------------------------------------------------ B09: torção


def test_b09_ex1_momento_resistente_pelas_armaduras():
    """[IB1] B09 ex. 1 (p. 636 a 639): 35 × 50, C25, 4 + 4 ø12,5 (Asl = 9,82 cm²), estribo ø6,3 c/5,5 (A90 = 0,312
    cm²), he = 8,5 cm, Ae = 26,5·41,5 = 1100 cm², ue = 136 cm. tg θ = √((A90/s)·ue/Asl) = 0,886 (θ = 41,54°);
    TRd3 = TRd4 = 61,20 kN·m. Oráculo inverso: com TSd = 61,20 kN·m e esse θ o motor pede exatamente essas
    armaduras (17.5.1.6)."""
    theta = math.degrees(math.atan(math.sqrt(0.312 / 5.5 * 136 / 9.82)))
    assert math.tan(math.radians(theta)) == pytest.approx(0.886, abs=1e-3)
    r = tor.dimensionar(35, 50, flx.concreto(25), 6120.0, theta, c1=4.25, he=8.5)
    assert r.parede.ae == pytest.approx(1100.0, abs=0.5)
    assert r.parede.ue == pytest.approx(136.0)
    assert r.a90 * 5.5 == pytest.approx(0.312, abs=0.01)
    assert r.asl * r.parede.ue == pytest.approx(9.82, abs=0.01)


def test_b09_ex1_trd2_com_sen_2theta_divergencia():
    """[IB1] B09 ex. 1: TRd2 = 0,5·αv2·fcd·Ae·he·sen 2θ (17.5.1.5) = 0,5·0,90·1,786·1100·8,5·0,9927 = 74,57 kN·m.
    O livro imprime 75,12 kN·m, sem o sen 2θ (D-664): a razão é exatamente 1/sen 2θ."""
    theta = math.degrees(math.atan(0.886))
    r = tor.dimensionar(35, 50, flx.concreto(25), 6120.0, theta, c1=4.25, he=8.5)
    mao = 0.5 * 0.90 * (2.5 / 1.4) * 1099.75 * 8.5 * math.sin(2 * math.radians(theta))
    assert r.trd2 == pytest.approx(mao, rel=1e-9)
    assert r.trd2 / 100 == pytest.approx(74.57, abs=0.05)
    assert 75.12 * math.sin(2 * math.radians(theta)) == pytest.approx(r.trd2 / 100, abs=0.05)


def test_b09_ex2_dimensionamento():
    """[IB1] B09 ex. 2 (p. 639 a 641): Tsd = 56 kN·m, c1 = 4,3 cm, he = 9 cm, Ae = 26·41 = 1066 cm², ue = 134 cm,
    θ = 45°: TRd2 = 0,45·1,786·1066·9 = 77,09 kN·m; a90 = 5600/(2·1066·43,48) = 6,04 cm²/m por face;
    Asl = asl·ue = 8,095 cm² (o livro escreve cm²/m); faces 1,57 / 1,57 / 2,48 cm²."""
    r = tor.dimensionar(35, 50, flx.concreto(25), 5600.0, 45.0, c1=4.3, he=9.0)
    assert r.parede.ae == pytest.approx(1066.0)
    assert r.parede.ue == pytest.approx(134.0)
    assert r.trd2 / 100 == pytest.approx(77.09, abs=0.05)
    assert r.a90 * 100 == pytest.approx(6.04, abs=0.01)
    assert r.asl * r.parede.ue == pytest.approx(8.095, abs=0.01)
    assert r.asl_face(horizontal=True) == pytest.approx(1.57, abs=0.01)
    assert r.asl_face(horizontal=False) == pytest.approx(2.48, abs=0.01)


def test_b09_ex3_viga_com_torcao_cortante_e_flexao():
    """[IB1] B09 ex. 3 (p. 642 a 646): viga 35/50, C25, Tk = 44 kN·m (TSd = 61,6), Mk = 30,8 kN·m, Vk,face = 37 kN
    (VSd = 51,8), d = 45 cm; c1 = 16/2 + 8 + 30 = 46 mm, he = 2·c1 = 9,2 cm, Ae = 25,8·40,8 = 1052,6 cm²,
    ue = 133,2 cm, θ = 45°.
    Torção: TRd2 = 0,45·1,786·1052,6·9,2 = 77,82 kN·m (o livro imprime 77,09, cópia do ex. 2, D-664);
    a90 = asl = 6160/(2·1052,6·43,48) = 6,73 cm²/m; faces 0,0673·25,8 = 1,74 cm² e 0,0673·40,8 = 2,75 cm².
    Cortante: VRd2 = 683,40 kN; fctm = 2,56 MPa; VSd,min = 184,42 kN > 51,8 → asw = asw,min.
    Interação (17.7.2.2): 51,8/683,4 + 61,6/77,82 = 0,867 < 1.
    Flexão: Mk = 30,8 kN·m → As = 2,25 cm² < As,min = 0,15 %·35·50 = 2,63 cm²."""
    c25 = flx.concreto(25)
    v = cort.dimensionar(35, 45, c25, 51.8)
    assert v.vrd2 == pytest.approx(683.40, abs=0.3)
    assert c25.fctm == pytest.approx(2.56, abs=0.01)
    assert v.vsd_min == pytest.approx(184.42, abs=0.3)
    assert v.usa_minima
    r = tor.dimensionar(35, 50, c25, 6160.0, 45.0, c1=4.6, he=9.2, cortante=v)
    assert r.parede.ae == pytest.approx(1052.6, abs=0.1)
    assert r.parede.ue == pytest.approx(133.2)
    assert r.trd2 / 100 == pytest.approx(77.82, abs=0.05)
    assert r.a90 * 100 == pytest.approx(6.73, abs=0.01)
    assert r.asl * 100 == pytest.approx(6.73, abs=0.01)
    assert r.asl_face(horizontal=True) == pytest.approx(1.74, abs=0.01)
    assert r.asl_face(horizontal=False) == pytest.approx(2.75, abs=0.01)
    assert r.interacao == pytest.approx(51.8 / 683.4 + 61.6 / 77.82, abs=1e-3)
    assert r.ok
    f = flx.dimensionar(35, 50, 5, 25, 3080.0)
    assert f.as_calc == pytest.approx(2.25, abs=0.02)
    assert f.as_min == pytest.approx(2.63, abs=0.01)
