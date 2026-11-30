"""Item 8.30: ductilidade da estaca da cortina pelos domínios do ELU (decisão do engenheiro, Rodrigo,
2026-10-27 — docs/DUVIDAS.md D-139): sem o x/d ≤ 0,45/0,35 da NBR 6118:2026, 14.6.4.3 (vigas e
lajes); a seção resiste nos domínios 2 ou 3 da 17.2.2, isto é, a barra MAIS TRACIONADA escoa,
εs ≥ εyd = fyd/Es; domínio 4 (εs < εyd) não atende. Pior das duas orientações das barras (D-92).

Oráculos À MÃO (só aritmética; o mesmo procedimento do oráculo do 8.10 — bloco 0,8x com
σcd = 0,9·0,85·fcd, barras discretas, concreto deslocado descontado, Es 210 GPa, εcu 3,5 ‰):
  εyd = fyd/Es = (500/1,15)/210 000 = 434,78/210 000 = 2,0704 ‰ (CA-50, γs 1,15).
  Fronteira dos domínios 3/4: x34 = εcu/(εcu + εyd)·d = 3,5/5,5704·d = 0,62832·d, d = profundidade
  da barra MAIS TRACIONADA. ΣN(x) cresce com x (8.10), então: ΣN(x34) > 0 ⇔ x_eq < x34 ⇔ εs > εyd;
  ΣN(x34) < 0 ⇔ domínio 4. Nos domínios 3/4, εs = εcu·(d − x)/x.

(a) PASSA A ATENDER — caso 2 do 8.10: D 0,40, c 0,075, espiral Ø6,3, 12 Ø20, C30, γc 1,4, CA-50.
    Antes reprovava por x/d = 0,635 > 0,45 (d útil no centroide das tracionadas, 8.10).
    r_s = 0,1087 m. Linha neutra do 8.10 (oráculo independente por fatias + brentq):
      A (barra no eixo): x = 0,156354, d = 0,20 + 0,1087 = 0,3087 m →
          εs = 3,5·(0,3087 − 0,156354)/0,156354 = 3,5·0,152346/0,156354 = 3,4103 ‰;
      B (simétricas, θ = 15° + 30°k): x = 0,155800, d = 0,20 + 0,1087·cos 15° = 0,304996 m →
          εs = 3,5·(0,304996 − 0,155800)/0,155800 = 3,5·0,149196/0,155800 = 3,3517 ‰ (governa).
    3,35 ‰ ≥ 2,07 ‰ → domínio 3 (x23 = 3,5/13,5·d = 0,0791 < x), ATENDE.
    Conferência pela fronteira (B): x34 = 0,62832·0,304996 = 0,191636; bloco h = 0,153309,
      cos α = (0,20 − 0,153309)/0,20 = 0,233457 → A = 0,0443264 m², Cc = 16 392,9·0,0443264 =
      726,64 kN; barras (ε = 3,5‰·(x34 − y)/x34): y 0,095004 (×2) +1,765 ‰ → +370,62 MPa, inteira
      no bloco (A_desl 3,1416 cm²), F = +111,28; y 0,123137 (×2) +1,251 ‰, F = +77,39; y 0,171866
      (×2) +0,361 ‰, F = +23,82; y 0,228134 (×2) −0,667 ‰, F = −43,98; y 0,276863 (×2) −1,557 ‰,
      F = −102,69; y 0,304996 (×2) −2,070 ‰ = −fyd, F = −136,59.
      ΣN = 726,64 + 2·(111,28 + 77,39 + 23,82 − 43,98 − 102,69 − 136,59) = +585,1 kN > 0 → x < x34 ✓.

(b) SUPER-ARMADA, REPROVA (domínio 4) — D 0,40, c 0,075, espiral Ø8, 8 Ø32 (ρ = 64,34/1256,6 =
    5,12 %, verificada com o máximo de 8 % das emendas para isolar a ductilidade), C30, γc 2,7
    (hélice CAA II, D-95): σcd = 0,9·0,85·30/2,7 = 8,500 MPa; r_s = 0,20 − 0,075 − 0,008 − 0,016 =
    0,101 m; A_barra = 8,0425 cm².
    ORIENTAÇÃO B (θ = 22,5° + 45°k): y = 0,20 ∓ 0,101·cos 22,5° = 0,106688 (×2) e 0,293312 (×2);
      0,20 ∓ 0,101·cos 67,5° = 0,161349 (×2) e 0,238651 (×2); d = 0,293312.
      x34 = 0,62832·0,293312 = 0,184294; bloco h = 0,147435, cos α = 0,262823 → A = 0,0420506 m²,
      Cc = 8 500·0,0420506 = 357,43 kN.
        y 0,106688 (×2): ε = +1,4738 ‰, σ = +309,51 MPa, inteira no bloco (A_desl 8,0425 cm²):
                         F = 248,92 − 6,84 = +242,09 kN
        y 0,161349 (×2): ε = +0,4358 ‰, σ = +91,51 MPa, A_desl 0,2228 cm² (2,1 mm da barra no
                         bloco): F = 73,60 − 0,19 = +73,41
        y 0,238651 (×2): ε = −1,0323 ‰, σ = −216,79 MPa, F = −174,35
        y 0,293312 (×2): ε = −2,0704 ‰ = −fyd, F = −349,67
      ΣN(x34) = 357,43 + 2·(242,09 + 73,41 − 174,35 − 349,67) = −59,63 kN < 0 → x_eq > x34 →
      DOMÍNIO 4. Equilíbrio (bisseção à mão): x = 0,186287 → εs = 3,5·(0,293312 − 0,186287)/
      0,186287 = 2,0108 ‰ < 2,0704 ‰ → NÃO ATENDE.
    ORIENTAÇÃO A (barra no eixo): d = 0,20 + 0,101 = 0,301, x34 = 0,189125; equilíbrio
      x = 0,185949 < x34 → εs = 3,5·(0,301 − 0,185949)/0,185949 = 2,1655 ‰ (domínio 3).
    A pior orientação (B) governa: NÃO ATENDE, mesmo com a outra orientação escoando.

(c) FRONTEIRA εs = εyd — mesma seção e orientação B de (b), com a área da barra A_b livre: em
    x = x34 as deformações e as tensões não dependem de A_b, logo ΣN(x34) = 0 é LINEAR em A_b:
      A_b,lim = (Cc − σcd·ΣA_desl)/(−Σσ_i) = (357,43 − 8 500·16,5306e-4)/(501,10 MPa·10³)
              = (357,43 − 14,05)/501 101 = 6,8525 cm²  (Σσ_i = 2·(309,51 + 91,51 − 216,79 − 434,78)
              = −501,10 MPa; ΣA_desl = 2·(8,0425 + 0,2228) = 16,5306 cm²).
    Com A_b,lim: x_eq = x34 = 0,184294 e εs = εyd (domínio 3/4 na fronteira); A_b um pouco maior →
    domínio 4; um pouco menor → domínio 3. MRd(A_b,lim) = 150,94 kN·m (soma dos momentos na mesma
    tabela: 40,72 + 2·(19,15 + 2,42 + 5,74 + 27,80)).

(d) O MRd do caso 1 do 8.10 com γc 2,7 NÃO muda (test_cortina_processo.py, oráculo 2):
    D 0,60, 8 Ø16 → 140,50 kN·m (B), x/d = 0,433 (agora informativo). εs da barra mais tracionada:
    B: x = 0,158116, d = 0,49466 → 3,5·0,336544/0,158116 = 7,4497 ‰ (= a tabela do oráculo);
    A: x = 0,156749, d = 0,5107 → 7,9032 ‰. Domínio 3, ATENDE.
"""
import math

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as S

C30 = dict(fck=30., fyk=500., gamma_c=1.4, gamma_s=1.15)
C30_HELICE = dict(fck=30., fyk=500., gamma_c=2.7, gamma_s=1.15)
EYD = 500 / 1.15 / 210000            # 2,0704 ‰
X34_D = 3.5 / (3.5 + EYD * 1000)     # 0,62832


def _ap(v, ref, rel=2e-3):
    return abs(v - ref) <= rel * abs(ref)


def _ck(r, nome=S.VERIF_DUCT):
    return {c['verificacao']: c for c in r['checks']}[nome]


def test_eps_yd_e_fronteira_x34():
    assert _ap(EYD, 2.0704e-3, 1e-4) and _ap(X34_D, .62832, 1e-4)
    m = S.materiais(30., 500., 2.7, 1.15)
    assert _ap(m['eps_yd'], 2.0704e-3, 1e-4)


# ------------------------------------------------------------------------- (a) passa a atender
def test_a_x_d_acima_de_045_mas_barra_escoa_atende():
    D, c, pe, n, phi = .40, .075, 6.3, 12, 20.
    p = S.mrd_pior(D, n, phi, c, pe, **C30)
    a, b = p['eixo'], p['simetricas']
    assert _ap(a['x'], .156354, 1e-4) and _ap(b['x'], .155800, 1e-4)
    assert _ap(a['d'], .3087, 1e-6) and _ap(b['d'], .304996, 1e-5)
    assert _ap(a['eps_s'], 3.4103e-3, 1e-3) and _ap(b['eps_s'], 3.3517e-3, 1e-3)
    assert p['ductil_governa'] == 'simetricas' and _ap(p['eps_s_min'], 3.3517e-3, 1e-3)
    assert p['dominio_ductil'] == 3 and p['escoa']
    # x34 do B pela fórmula; o x de equilíbrio fica abaixo
    assert _ap(.304996 * X34_D, .191636, 1e-4) and b['x'] < .191636
    # x/d continua calculado (informativo): 0,635 > 0,45
    assert _ap(p['x_d_max'], .6347, 1e-3)
    r = S.dimensionar_flexao(100., D, n, phi, c, pe, **C30)
    ck = _ck(r)
    assert ck['estado'] == EST.ATENDE and r['estado'] == EST.ATENDE
    assert _ap(ck['valor'], 3.3517e-3, 1e-3) and _ap(ck['limite'], EYD, 1e-9)
    assert ck['dominio'] == 3
    assert 'x/d = 0,635 (informativo' in ck['detalhe'] and 'εyd = 2,070 ‰' in ck['detalhe']
    assert 'εs = 3,352 ‰' in ck['detalhe']
    assert not any('x/d' in k['verificacao'] for k in r['checks'])
    assert r['eps_s'] == pytest.approx(p['eps_s_min']) and r['dominio'] == 3


# ------------------------------------------------------------------------- (b) domínio 4 reprova
def test_b_super_armada_dominio_4_nao_atende():
    D, c, pe, n, phi = .40, .075, 8., 8, 32.
    p = S.mrd_pior(D, n, phi, c, pe, **C30_HELICE)
    a, b = p['eixo'], p['simetricas']
    assert _ap(b['d'], .293312, 1e-5) and _ap(b['x'], .186287, 1e-4)
    assert b['x'] > .293312 * X34_D                     # x > x34 = 0,184294 → domínio 4
    assert _ap(b['eps_s'], 2.0108e-3, 1e-3) and b['dominio'] == 4 and not b['escoa']
    assert _ap(a['x'], .185949, 1e-4) and _ap(a['eps_s'], 2.1655e-3, 1e-3) and a['dominio'] == 3
    assert p['ductil_governa'] == 'simetricas' and not p['escoa'] and p['dominio_ductil'] == 4
    r = S.dimensionar_flexao(100., D, n, phi, c, pe, **C30_HELICE, com_emendas=True,
                             sugerir=False)
    ck = _ck(r)
    assert ck['estado'] == EST.NAO_ATENDE and r['estado'] == EST.NAO_ATENDE
    # é a única reprovação (flexão, mínima, máxima de 8 % e detalhamento atendem)
    assert [k['verificacao'] for k in r['checks'] if k['estado'] != EST.ATENDE] == [S.VERIF_DUCT]
    assert ck['detalhe'].startswith('domínio 4: εs = 2,011 ‰ < εyd = 2,070 ‰ na barra mais '
                                    'tracionada')
    assert 'aumentar D ou reduzir a armadura' in ck['detalhe']


def test_b_soma_a_mao_na_fronteira_e_negativa():
    """ΣN(x34) da orientação B por `esforcos_secao` = −59,63 kN (tabela do cabeçalho)."""
    rs = S.raio_barras(.40, .075, 8., 32.)
    assert _ap(rs, .101, 1e-9)
    ys = [.2 - rs * math.cos(math.pi / 8 + 2 * math.pi * i / 8) for i in range(8)]
    mat = S.materiais(**C30_HELICE)
    x34 = max(ys) * X34_D
    sec = S.esforcos_secao(x34, .40, ys, S.area_barra(32.), 32., mat)
    assert _ap(sec['Cc'], 357.43, 1e-4) and _ap(sec['N'], -59.63, 1e-3)


# ------------------------------------------------------------------------- (c) fronteira εs = εyd
def test_c_fronteira_eps_igual_eps_yd():
    Ab_lim = (357.430 - 8500. * 16.5306e-4) / 501101.      # m², à mão (cabeçalho)
    assert _ap(Ab_lim, 6.8525e-4, 1e-4)
    kw = dict(theta0=math.pi / 8)
    r = S.momento_resistente(.40, 8, 32., .075, 8., **C30_HELICE, A_barra=Ab_lim, **kw)
    assert _ap(r['x'], .184294, 1e-4) and _ap(r['eps_s'], EYD, 1e-4)
    assert _ap(r['MRd'], 150.94, 1e-3)
    mais = S.momento_resistente(.40, 8, 32., .075, 8., **C30_HELICE, A_barra=Ab_lim * 1.001, **kw)
    menos = S.momento_resistente(.40, 8, 32., .075, 8., **C30_HELICE, A_barra=Ab_lim * .999, **kw)
    assert mais['dominio'] == 4 and not mais['escoa'] and mais['eps_s'] < EYD
    assert menos['dominio'] == 3 and menos['escoa'] and menos['eps_s'] > EYD


# ------------------------------------------------------------------------- (d) MRd do caso 1
def test_d_mrd_caso1_gamma_c_27_inalterado():
    p = S.mrd_pior(.60, 8, 16., .075, 6.3, **C30_HELICE)
    assert _ap(p['MRd'], 140.50, 5e-4) and p['governa'] == 'simetricas'
    assert _ap(p['x_d_max'], .43333, 5e-4)
    assert _ap(p['simetricas']['eps_s'], 7.4497e-3, 1e-3) and _ap(p['eixo']['eps_s'], 7.9032e-3, 1e-3)
    assert p['dominio_ductil'] == 3 and p['escoa']
    r = S.dimensionar_flexao(130., .60, 8, 16., .075, 6.3, **C30_HELICE)
    assert _ck(r)['estado'] == EST.ATENDE and _ap(r['MRd'], 140.50, 5e-4)


def test_dominio_2_eps_s_igual_10_por_mil():
    """Caso 1 do 8.10 (γc 1,4), barra no eixo: domínio 2, polo εs = εsu = 10 ‰ na barra extrema."""
    r = S.momento_resistente(.60, 8, 16., .075, 6.3, **C30)
    assert r['dominio'] == 2 and _ap(r['eps_s'], .010, 1e-9) and r['escoa']


def test_sem_armadura_ductilidade_nao_atende():
    r = S.dimensionar_flexao(0., .60, 0, 16., .075, 6.3, **C30, sugerir=False)
    assert _ck(r)['estado'] == EST.NAO_ATENDE


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
