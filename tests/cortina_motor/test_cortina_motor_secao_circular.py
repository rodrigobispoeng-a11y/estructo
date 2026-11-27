"""Item 8.10: seção circular de concreto armado à flexão (N = 0, D-80), NBR 6118:2026 (D-72, D-92).

Oráculos independentes — contas À MÃO escritas aqui; nenhum número de ábaco ou de livro transcrito
de memória (não havia livro de ábaco de seção circular disponível: o ponto de ábaco pedido no
ROADMAP fica em falta — D-92 hip. 11). Três níveis:
- caso 1 aberto barra a barra (só `math`), com a fórmula fechada do segmento;
- `_secao_mao`: reimplementação manual do procedimento (mesma fórmula fechada do segmento);
- `_secao_fatias` + `brentq`: integração em FATIAS HORIZONTAIS do bloco comprimido e do concreto
  deslocado (sem a fórmula do segmento; numpy) e raiz por `scipy.optimize.brentq` — independente do
  módulo e da fórmula fechada; usada nos casos 1, 2 e 3 (conferida em 6 algarismos pelo revisor).

HIPÓTESES DO PROCEDIMENTO (NBR 6118:2026):
- 17.2.2: seções planas; domínio 2 com εs = 10 ‰ na barra mais tracionada, domínios 3/4 com
  εc = εcu = 3,5 ‰ (fck ≤ 50, 8.2.10.1); retângulo de altura λx = 0,8x com σcd = 0,9·αc·ηc·fcd
  (largura paralela à LN diminui para a borda comprimida — seção circular; D-92 hip. 2);
- aço elastoplástico, Es = 210 GPa (8.3.5), fyd = fyk/1,15; concreto deslocado pelas barras
  descontado (área do círculo da barra dentro do bloco; D-92 hip. 4);
- segmento circular de altura h num círculo de raio R: α = arccos((R − h)/R),
  A = R²(α − sen α cos α), v̄ = 2R sen³α / [3(α − sen α cos α)] (centroide ao centro).
  Dedução (conferida no teste do segmento por integração numérica): A = ∫ 2√(R² − v²) dv de R − h a
  R; com v = R cos t, A = R²∫₀^α 2 sen²t dt = R²(α − sen α cos α); momento estático
  ∫ v·2√(R² − v²) dv = (2/3)(R² − v²)^(3/2) |_(R−h) = (2/3)R³ sen³α → v̄ = 2R sen³α/[3(α − sen α cos α)].

CASO 1 — D = 0,60 m, c = 0,075 m, espiral Ø6,3, 8 Ø16, C30, CA-50, γc = 1,4, γs = 1,15, N = 0.
  r_s = 0,30 − 0,075 − 0,0063 − 0,008 = 0,2107 m; A_barra = π·0,016²/4 = 2,0106 cm².
  fcd = 30/1,4 = 21,4286 MPa; σcd = 0,9·0,85·21,4286 = 16,3929 MPa; fyd = 434,78 MPa;
  εyd = 434,78/210000 = 2,070 ‰.
  ORIENTAÇÃO A (barra no eixo, θ = 0°, 45°, …, 315°): v = r_s·cos θ = 0,2107; 0,14899 (×2); 0 (×2);
  −0,14899 (×2); −0,2107 → profundidades y = R − v = 0,0893; 0,15101 (×2); 0,30 (×2);
  0,44899 (×2); 0,5107 m → d = 0,5107 m.
  Linha neutra (equilíbrio por tentativas/bisseção à mão): x = 0,119481 m.
  x23 = 3,5/(3,5 + 10)·0,5107 = 0,13240 > x → DOMÍNIO 2: εc = 10‰·x/(d − x) =
      10·0,119481/0,391219 = 3,0541 ‰ (< 3,5 ‰).
  Bloco: h = 0,8·0,119481 = 0,095585 m; cos α = (0,30 − 0,095585)/0,30 = 0,681384 → α = 0,821144 rad,
      sen α = 0,731926; α − sen α cos α = 0,821144 − 0,498723 = 0,322421;
      A_c = 0,09·0,322421 = 0,0290179 m²; v̄ = 0,6·0,731926³/(3·0,322421) = 0,243225 m;
      Cc = 16 392,9·0,0290179 = 475,69 kN; Cc·v̄ = 115,70 kN·m.
  Barras (ε_i = εc·(x − y_i)/x; σ = Es·ε, |σ| ≤ fyd; F = A_b·σ − σcd·A_desl; M = F·(R − y_i)):
      y = 0,0893 : ε = +0,7715 ‰, σ = +162,01 MPa; a barra (0,0813 a 0,0973) corta o bloco
                   (0,0956): segmento de altura 0,014285 do círculo r = 0,008 → A_desl = 1,8947 cm²;
                   F = 32,573 − 3,106 = +29,467 kN; M = +6,209 kN·m
      y = 0,15101 (×2): ε = −0,8060 ‰, σ = −169,26 MPa, F = −34,031, M = −5,070 (cada)
      y = 0,30 (×2): ε = −4,614 ‰ → −fyd, F = −87,418, M = 0
      y = 0,44899 (×2): ε = −8,423 ‰ → −fyd, F = −87,418, M = +13,024 (cada)
      y = 0,5107 : ε = −10 ‰ → −fyd, F = −87,418, M = +18,419
  ΣN = 475,69 + 29,467 − 2·34,031 − 5·87,418 = 0,00 ✓
  MRd = 115,70 + 6,209 − 2·5,070 + 2·13,024 + 18,419 = 156,23 kN·m.
  ORIENTAÇÃO B (barras simétricas, θ = 22,5° + k·45°): mesmo procedimento → x = 0,121571 m,
  d = 0,30 + 0,2107·cos 22,5° = 0,494661 m, MRd = 159,34 kN·m. PIOR = A (156,23 kN·m).
  SEM descontar o concreto deslocado (fatias): A → x = 0,119132, MRd = 156,289 (o desconto REDUZ
  o MRd — conservador nos casos testados; D-92 hip. 4); B → igual (nenhuma barra no bloco).
  x/d (INFORMATIVO desde o item 8.30, D-139; D-92 hip. 5): d útil = centroide das tracionadas (y > x):
  A: (2·0,15101 + 2·0,30 + 2·0,44899 + 0,5107)/7 = 2,3107/7 = 0,330100 m → x/d = 0,119481/0,3301 =
  0,36195; B: (2·0,219369 + 2·0,380631 + 2·0,494661)/6 = 0,364887 → x/d = 0,121571/0,364887 =
  0,33317; maior = 0,362 (com d da barra extrema seria 0,234). A ductilidade é verificada pelo
  escoamento da barra mais tracionada (17.2.2, D-139; oráculos em test_cortina_ductilidade.py).

CASO 2 — barras simétricas governam; x/d > 0,45, mas a barra mais tracionada escoa (domínio 3) →
  ductilidade ATENDE desde o item 8.30 (D-139; antes reprovava por x/d): D = 0,40, c = 0,075, Ø_esp 6,3,
  12 Ø20 (ρ = 37,70/1256,6 = 3,0 %), C30/CA-50. r_s = 0,20 − 0,075 − 0,0063 − 0,010 = 0,1087 m.
  A: d (barra extrema) = 0,3087; ΣN(x = 0,45·0,3087) < 0 → x/d > 0,45 já com o d maior;
  equilíbrio: MRd_A = 149,77, MRd_B = 148,67 kN·m (B governa; sem desconto 150,44 e 149,52),
  domínio 3 (x23/d = 0,259; x34/d = 3,5/(3,5 + 2,070) = 0,628).
  A: y = 0,2 − 0,1087·cos(30°k) = 0,0913; 0,10586 (×2); 0,14565 (×2); 0,2 (×2); 0,25435 (×2);
  0,29414 (×2); 0,3087; x = 0,156354 → tracionadas: 0,2 (×2), 0,25435 (×2), 0,29414 (×2), 0,3087 →
  d útil = 1,80568/7 = 0,257954, x/d = 0,6061. B: d útil = 0,245465, x/d = 0,1558/0,245465 = 0,6347.
  Com d útil, nenhuma armação de D 0,40 (c 0,075) chegaria a MRd = 100 kN·m com x/d ≤ 0,45 (fato
  numérico mantido como informação; o critério deixou de ser x/d). εs da barra mais tracionada:
  A 3,5·(0,3087 − 0,156354)/0,156354 = 3,410 ‰; B 3,352 ‰ ≥ εyd 2,070 ‰ → atende, sem sugestão.

CASO 3 — mínimos (caso 1): Ac = π·0,6²/4 = 0,282743 m²; 0,4 %·Ac = 11,310 cm² (pilar,
  17.3.5.3.1); W0 = π·0,6³/32 = 0,0212058 m³; fctm = 0,3·30^(2/3) = 2,8965 MPa; fctk,sup =
  1,3·2,8965 = 3,7655 MPa; Md,mín = 0,8·0,0212058·3765,5 = 63,88 kN·m; As,flex (MRd = Md,mín) fica
  abaixo de 0,4 % (MRd(8 Ø16 = 16,08 cm²) = 156 ≫ 63,9) e acima de 0,15 %·Ac = 4,241 cm² →
  governa o pilar: As,mín = 11,31 cm². Máxima 4 %·Ac = 113,10 cm² (8 % = 226,19 com emendas).
  Detalhamento do caso 1: corda = 2·0,2107·sen 22,5° = 0,16126 m, livre = 0,14526 m ≥ 20 mm;
  arco = 2π·0,2107/8 = 0,16549 m ≤ mín(1,20; 0,40).

CASO 4 — ábaco adimensional: não se usa número de ábaco (não recalculável aqui sem o próprio
  procedimento). Verifica-se a propriedade em que os ábacos se apoiam: com ν = 0 e c/D, Ø/D, ρ
  fixos, μ = MRd/(Ac·D·fcd) e ω = As·fyd/(Ac·fcd) não dependem de D (MRd ∝ D³, x ∝ D).
"""
import math
import types

import numpy as np
import pytest
from scipy.optimize import brentq

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as S


@pytest.fixture(autouse=True)
def _diagrama_retangular(monkeypatch):
    """Item 8.37e (D-155): o padrão passou à parábola-retângulo sem o 0,9; os oráculos à mão deste
    arquivo são do diagrama RETANGULAR (λx, 0,9·αc·ηc·fcd), que continua disponível — fixado aqui.
    A parábola tem os seus oráculos em `test_cortina_padroes_837e.py`."""
    monkeypatch.setattr(S, 'DIAGRAMA_PADRAO', 'retangular')

REL = 2e-3      # 0,2 % (o oráculo pede ≤ 2 %)
C30 = dict(fck=30., fyk=500., gamma_c=1.4, gamma_s=1.15)


def _ap(v, ref, rel=REL, abs_=1e-9):
    return abs(v - ref) <= max(rel * abs(ref), abs_)


# --------------------------------------------------------------------- conta à mão independente
def _seg_mao(r, h):
    h = min(max(h, 0.), 2 * r)
    if h <= 0:
        return 0., 0.
    a = math.acos((r - h) / r)
    k = a - math.sin(a) * math.cos(a)
    return r * r * k, 2 * r * math.sin(a) ** 3 / (3 * k)


def _secao_mao(D, c, pe, n, phi, th0, x, fck=30.):
    """ΣN e ΣM (centro) da seção circular para a LN x, pelo procedimento descrito no cabeçalho
    (só para fck ≤ 50, CA-50, γc 1,4, γs 1,15)."""
    R, ph = D / 2, phi / 1000
    rs = R - c - pe / 1000 - ph / 2
    Ab = math.pi * ph ** 2 / 4
    scd = .9 * .85 * fck / 1.4 * 1000
    fyd, Es, ecu = 500 / 1.15 * 1000, 210e6, 3.5e-3
    ys = [R - rs * math.cos(th0 + 2 * math.pi * i / n) for i in range(n)]
    d = max(ys)
    et = .010 * x / (d - x) if x <= ecu / (ecu + .010) * d else ecu
    h = .8 * x
    A, vb = _seg_mao(R, h)
    N, M = scd * A, scd * A * vb
    for y in ys:
        s = max(-fyd, min(fyd, Es * et * (x - y) / x))
        Ad, _ = _seg_mao(ph / 2, h - (y - ph / 2))
        F = Ab * s - scd * Ad
        N, M = N + F, M + F * (R - y)
    return N, M, d


def _x_mao(D, c, pe, n, phi, th0):
    lo, hi = 1e-9, D
    for _ in range(200):
        m = (lo + hi) / 2
        if _secao_mao(D, c, pe, n, phi, th0, m)[0] > 0:
            hi = m
        else:
            lo = m
    return (lo + hi) / 2


def _secao_fatias(D, c, pe, n, phi, th0, x, A_barra=None, descontar=True, fck=30., nf=20000):
    """ΣN, ΣM (centro) e ys por FATIAS HORIZONTAIS: bloco de 0 a 0,8x em nf faixas de largura
    2√(R² − v²) (ponto médio); concreto deslocado de cada barra também por faixas do círculo da
    barra. Sem a fórmula do segmento. C30/CA-50, γc 1,4, γs 1,15."""
    R, ph = D / 2, phi / 1000
    rs = R - c - pe / 1000 - ph / 2
    Ab = math.pi * ph ** 2 / 4 if A_barra is None else A_barra
    scd = .9 * .85 * fck / 1.4 * 1000
    fyd, Es, ecu = 500 / 1.15 * 1000, 210e6, 3.5e-3
    ys = [R - rs * math.cos(th0 + 2 * math.pi * i / n) for i in range(n)]
    d = max(ys)
    et = .010 * x / (d - x) if x <= ecu / (ecu + .010) * d else ecu
    h = .8 * x
    yy = (np.arange(nf) + .5) / nf * h
    w = 2 * np.sqrt(np.maximum(R * R - (R - yy) ** 2, 0.))
    N = scd * float(np.sum(w)) * h / nf
    M = scd * float(np.sum(w * (R - yy))) * h / nf
    for y in ys:
        s = max(-fyd, min(fyd, Es * et * (x - y) / x))
        Ad = 0.
        a, b = y - ph / 2, min(y + ph / 2, h)
        if descontar and b > a:
            m = 4000
            tt = a + (np.arange(m) + .5) / m * (b - a)
            Ad = float(np.sum(2 * np.sqrt(np.maximum((ph / 2) ** 2 - (tt - y) ** 2, 0.)))) * (b - a) / m
        F = Ab * s - scd * Ad
        N, M = N + F, M + F * (R - y)
    return N, M, ys


def _resolve_fatias(D, c, pe, n, phi, th0, **kw):
    """x por brentq (ΣN = 0), MRd e d útil (centroide das barras tracionadas, y > x)."""
    x = brentq(lambda x: _secao_fatias(D, c, pe, n, phi, th0, x, **kw)[0], 1e-6, D, xtol=1e-12)
    _, M, ys = _secao_fatias(D, c, pe, n, phi, th0, x, **kw)
    trac = [y for y in ys if y > x]
    return x, M, sum(trac) / len(trac)


# --------------------------------------------------------------------- fatias (independente)
@pytest.mark.parametrize('n, phi, D, th0, x_ref, M_ref, du_ref', [
    (8, 16., .60, 0., .119481, 156.234, .330100),
    (8, 16., .60, math.pi / 8, .121571, 159.344, .364887),
    (12, 20., .40, 0., .156354, 149.771, .257954),
    (12, 20., .40, math.pi / 12, .155800, 148.669, .245465),
])
def test_fatias_brentq_casos_1_e_2(n, phi, D, th0, x_ref, M_ref, du_ref):
    x, M, du = _resolve_fatias(D, .075, 6.3, n, phi, th0)
    assert _ap(x, x_ref, 2e-5) and _ap(M, M_ref, 2e-5) and _ap(du, du_ref, 2e-5)
    r = S.momento_resistente(D, n, phi, .075, 6.3, **C30, theta0=th0)
    assert _ap(r['x'], x, 1e-5) and _ap(r['MRd'], M, 1e-5)
    assert _ap(r['d_util'], du, 1e-9) and _ap(r['x_d'], x / du, 1e-5)


def test_fatias_desconto_do_concreto_deslocado_reduz_mrd():
    """D-92 hip. 4: sem desconto (fatias) 156,289 (x 0,119132) e 149,523 (D 0,40, simétricas);
    com desconto 156,234 e 148,669 — o desconto reduz o MRd nos casos testados."""
    x, M, _ = _resolve_fatias(.6, .075, 6.3, 8, 16., 0., descontar=False)
    assert _ap(x, .119132, 2e-5) and _ap(M, 156.289, 2e-5)
    _, M2, _ = _resolve_fatias(.4, .075, 6.3, 12, 20., math.pi / 12, descontar=False)
    assert _ap(M2, 149.523, 2e-5)
    assert S.mrd_pior(.6, 8, 16., .075, 6.3, **C30)['MRd'] < M
    assert S.mrd_pior(.4, 12, 20., .075, 6.3, **C30)['MRd'] < M2


def test_fatias_caso3_minimo_de_flexao():
    """Caso 3: com a As,flex do módulo, as fatias dão MRd (pior orientação) = Md,mín = 63,88."""
    m = S.armadura_minima(.60, 8, 16., .075, 6.3, **C30)
    Ab = m['As_flex_md'] / 8
    Mf = min(_resolve_fatias(.6, .075, 6.3, 8, 16., th, A_barra=Ab)[1] for th in (0., math.pi / 8))
    Md_min = .8 * math.pi * .6 ** 3 / 32 * 1.3 * .3 * 30 ** (2 / 3) * 1000
    assert _ap(Md_min, 63.88, 1e-3) and _ap(Mf, Md_min, 1e-4)


# --------------------------------------------------------------------- geometria
def test_raio_das_barras_e_area():
    assert _ap(S.raio_barras(.60, .075, 6.3, 16.), .2107, rel=1e-9)
    assert _ap(S.area_barra(16.), math.pi * .016 ** 2 / 4, rel=1e-12)
    with pytest.raises(ValueError):
        S.raio_barras(.18, .075, 6.3, 25.)


def test_segmento_circular_formula_fechada():
    R = .3
    A, v = S.segmento_circular(R, R)                    # semicírculo: πR²/2 e 4R/(3π)
    assert _ap(A, math.pi * R * R / 2, 1e-12) and _ap(v, 4 * R / (3 * math.pi), 1e-12)
    A, v = S.segmento_circular(R, 2 * R)                # círculo inteiro
    assert _ap(A, math.pi * R * R, 1e-12) and abs(v) < 1e-12
    assert S.segmento_circular(R, 0.) == (0., 0.) and S.segmento_circular(R, -1.) == (0., 0.)
    # integração numérica por faixas (ponto médio, 20 000 faixas) — independente da fórmula
    for h in (.02, .0956, .25, .45):
        nf, a_, m_ = 20000, 0., 0.
        dv = h / nf
        for i in range(nf):
            vv = R - h + (i + .5) * dv
            w = 2 * math.sqrt(R * R - vv * vv)
            a_ += w * dv
            m_ += w * vv * dv
        A, v = S.segmento_circular(R, h)
        assert _ap(A, a_, 1e-4) and _ap(v, m_ / a_, 1e-4)


def test_espacamentos():
    e = S.espacamentos(.6, 8, .2107, 16.)
    assert _ap(e['corda'], 2 * .2107 * math.sin(math.pi / 8), 1e-12)
    assert _ap(e['corda'], .16126, 1e-4) and _ap(e['livre'], .14526, 1e-4)
    assert _ap(e['arco'], 2 * math.pi * .2107 / 8, 1e-12) and _ap(e['arco'], .16549, 1e-4)


def test_materiais_c30_e_c60():
    m = S.materiais(30., 500., 1.4, 1.15)
    assert _ap(m['sigma_cd'], .9 * .85 * 30 / 1.4 * 1000, 1e-12) and _ap(m['sigma_cd'], 16392.86, 1e-6)
    assert m['lam'] == .8 and m['eps_cu'] == 3.5e-3 and _ap(m['fyd'], 434782.6, 1e-6)
    assert _ap(m['eps_yd'], 2.0704e-3, 1e-4)
    # C60 (NBR 6118:2026, 8.2.10.1 e 17.2.2): εcu = 2,6 + 35·(0,3)^4 = 2,8835 ‰; λ = 0,8 − 10/400 =
    # 0,775; αc = 0,85·(1 − 10/200) = 0,8075; ηc = (40/60)^(1/3) = 0,873580
    m = S.materiais(60., 500., 1.4, 1.15)
    assert _ap(m['eps_cu'], 2.8835e-3, 1e-6) and _ap(m['lam'], .775, 1e-12)
    assert _ap(m['sigma_cd'], .9 * .8075 * .873580 * 60 / 1.4 * 1000, 1e-5)


# --------------------------------------------------------------------- caso 1 (oráculo principal)
def test_caso1_conta_aberta_barra_a_barra():
    """A conta do cabeçalho reproduzida passo a passo em x = 0,119481 m."""
    R, rs, x = .30, .2107, .119481
    Ab = math.pi * .016 ** 2 / 4
    scd, fyd, Es = .9 * .85 * 30 / 1.4 * 1000, 500 / 1.15 * 1000, 210e6
    d = R + rs
    assert x < 3.5 / 13.5 * d                           # domínio 2
    ec = .010 * x / (d - x)
    assert _ap(ec, 3.0541e-3, 1e-4)
    h = .8 * x
    ca = (R - h) / R
    al = math.acos(ca)
    assert _ap(ca, .681384, 1e-5) and _ap(al, .821144, 1e-5)
    k = al - math.sin(al) * ca
    Ac = R * R * k
    vb = 2 * R * math.sin(al) ** 3 / (3 * k)
    assert _ap(Ac, .0290179, 1e-5) and _ap(vb, .243225, 1e-5)
    Cc = scd * Ac
    assert _ap(Cc, 475.69, 1e-4)
    v = [rs * math.cos(i * math.pi / 4) for i in range(8)]
    N, M = Cc, Cc * vb
    tab = []
    for vi in v:
        y = R - vi
        eps = ec * (x - y) / x
        sig = max(-fyd, min(fyd, Es * eps))
        hb = h - (y - .008)                              # altura da barra dentro do bloco
        Ad = 0.
        if hb > 0:
            ab = math.acos((.008 - min(hb, .016)) / .008)
            Ad = .008 ** 2 * (ab - math.sin(ab) * math.cos(ab))
        F = Ab * sig - scd * Ad
        tab.append((y, eps, sig, Ad, F))
        N += F
        M += F * vi
    # barra do topo: ε = 0,7715 ‰, σ = 162,01 MPa, A_desl = 1,8947 cm², F = 29,467 kN
    y0, e0, s0, a0, f0 = tab[0]
    assert _ap(e0, .7715e-3, 1e-3) and _ap(s0, 162010., 1e-3) and _ap(a0, 1.8947e-4, 1e-3)
    assert _ap(f0, 29.467, 1e-3)
    assert _ap(tab[1][4], -34.031, 1e-3) and all(_ap(t[4], -87.418, 1e-4) for t in tab[2:7])
    assert abs(N) < .05                                  # ΣN ≈ 0 (sobre ~475 kN)
    assert _ap(M, 156.23, 5e-4)


def test_caso1_modulo_reproduz_a_conta():
    r = S.momento_resistente(.60, 8, 16., .075, 6.3, **C30, theta0=0.)
    assert _ap(r['x'], .119481, 1e-4) and _ap(r['MRd'], 156.23, 5e-4)
    assert _ap(r['d'], .5107, 1e-9) and r['dominio'] == 2 and _ap(r['eps_topo'], 3.0541e-3, 1e-3)
    sec = r['secao']
    assert abs(sec['N']) < 1e-6 and _ap(sec['Cc'], 475.69, 1e-4) and _ap(sec['v_c'], .243225, 1e-4)
    assert _ap(sec['barras'][0]['A_desl'], 1.8947e-4, 1e-3)
    b = S.momento_resistente(.60, 8, 16., .075, 6.3, **C30, theta0=math.pi / 8)
    assert _ap(b['x'], .121571, 1e-4) and _ap(b['MRd'], 159.34, 5e-4)
    assert _ap(b['d'], .3 + .2107 * math.cos(math.pi / 8), 1e-9)
    # conta à mão independente dá o mesmo equilíbrio
    for th0, ref in ((0., r), (math.pi / 8, b)):
        xm = _x_mao(.6, .075, 6.3, 8, 16., th0)
        assert _ap(xm, ref['x'], 1e-6) and _ap(_secao_mao(.6, .075, 6.3, 8, 16., th0, xm)[1],
                                                ref['MRd'], 1e-6)
    p = S.mrd_pior(.60, 8, 16., .075, 6.3, **C30)
    assert p['governa'] == 'eixo' and _ap(p['MRd'], 156.23, 5e-4)
    # ductilidade com d útil (centroide das tracionadas): A 0,119481/0,330100 = 0,36195 (governa)
    assert _ap(r['d_util'], 2.3107 / 7, 1e-9) and _ap(b['d_util'], .364887, 1e-5)
    assert _ap(p['x_d_max'], .119481 / .330100, 1e-4) and _ap(p['x_d_max'], .36195, 1e-4)


def test_rotacoes_intermediarias_nao_dao_menos_que_as_duas_extremas():
    """D-92 hip. 1: MRd(θ0) é periódico (2π/n) e simétrico; os extremos ficam em θ0 = 0 e π/n."""
    for n, phi in ((6, 16.), (7, 16.), (8, 16.), (12, 12.5)):
        p = S.mrd_pior(.60, n, phi, .075, 6.3, **C30)
        for k in range(1, 10):
            r = S.momento_resistente(.60, n, phi, .075, 6.3, **C30, theta0=k * math.pi / n / 10)
            assert r['MRd'] >= p['MRd'] * (1 - 1e-3)


# --------------------------------------------------------------------- caso 2
def test_caso2_simetricas_governam_e_ductilidade_pelo_dominio():
    D, c, pe, n, phi = .40, .075, 6.3, 12, 20.
    Nmao, _, d = _secao_mao(D, c, pe, n, phi, 0., .45 * (.2 + .1087))
    assert _ap(d, .3087, 1e-9) and Nmao < 0              # x/d > 0,45 pela conta à mão
    p = S.mrd_pior(D, n, phi, c, pe, **C30)
    assert p['governa'] == 'simetricas'
    assert _ap(p['eixo']['MRd'], 149.77, 1e-3) and _ap(p['simetricas']['MRd'], 148.67, 1e-3)
    assert _ap(p['eixo']['d_util'], 1.80568 / 7, 1e-4) and _ap(p['eixo']['x_d'], .6061, 1e-3)
    assert _ap(p['simetricas']['x_d'], .6347, 1e-3) and _ap(p['x_d_max'], .6347, 1e-3)
    assert p['eixo']['dominio'] == 3 and p['simetricas']['dominio'] == 3
    r = S.dimensionar_flexao(100., D, n, phi, c, pe, **C30)
    ck = {c_['verificacao']: c_ for c_ in r['checks']}
    assert ck['Flexão — seção circular']['estado'] == EST.ATENDE
    # item 8.30 (D-139): critério novo — domínio 3, barra mais tracionada escoa (3,352 ‰ ≥ 2,070 ‰)
    assert ck[S.VERIF_DUCT]['estado'] == EST.ATENDE and _ap(ck[S.VERIF_DUCT]['valor'], 3.3517e-3)
    assert r['estado'] == EST.ATENDE
    assert r['sugestao'] is None                          # atende: não há sugestão
    # informação (x/d deixou de ser critério): com d útil, toda n × Ø de D 0,40 com MRd ≥ 100 tem
    # x/d > 0,45 — enumeração mantida
    for ph in (10., 12.5, 16., 20.):
        for nn in range(6, 25):
            q = S.mrd_pior(D, nn, ph, c, pe, **C30)
            assert q['MRd'] < 100. or q['x_d_max'] > .45


# --------------------------------------------------------------------- caso sem armadura
def test_concreto_sem_armadura_mrd_zero():
    r = S.momento_resistente(.60, 0, 16., .075, 6.3, **C30)
    assert r['MRd'] == 0. and r['x'] == 0.
    r = S.momento_resistente(.60, 8, 16., .075, 6.3, **C30, A_barra=0.)
    assert r['MRd'] == 0.
    assert S.mrd_pior(.60, 0, 16., .075, 6.3, **C30)['MRd'] == 0.
    # armadura ínfima → MRd → 0 continuamente
    r = S.momento_resistente(.60, 8, 16., .075, 6.3, **C30, A_barra=1e-9)
    assert 0 < r['MRd'] < 1e-2


def test_md_nulo_atende_flexao():
    r = S.dimensionar_flexao(0., .60, 8, 16., .075, 6.3, **C30)
    assert r['checks'][0]['estado'] == EST.ATENDE and r['estado'] == EST.ATENDE


# --------------------------------------------------------------------- caso 3: mínimos/máximos
def test_armadura_minima_caso1():
    m = S.armadura_minima(.60, 8, 16., .075, 6.3, **C30)
    Ac = math.pi * .36 / 4
    assert _ap(m['Ac'], .282743, 1e-5)
    assert _ap(m['W0'], math.pi * .6 ** 3 / 32, 1e-12) and _ap(m['W0'], .0212058, 1e-5)
    assert _ap(m['fctk_sup'], 1.3 * .3 * 30 ** (2 / 3) * 1000, 1e-12)
    assert _ap(m['Md_min'], 63.88, 1e-3)
    assert _ap(m['As_pilar'], .004 * Ac, 1e-12) and _ap(m['As_pilar'], 11.310e-4, 1e-4)
    assert _ap(m['As_flex_abs'], .0015 * Ac, 1e-12)
    assert .0015 * Ac < m['As_flex_md'] < .004 * Ac
    # a As de flexão é a que dá MRd (pior orientação) = Md,mín
    r = S.mrd_pior(.60, 8, 16., .075, 6.3, **C30, A_barra=m['As_flex_md'] / 8)
    assert _ap(r['MRd'], m['Md_min'], 1e-5)
    assert _ap(m['As_min'], 11.310e-4, 1e-4) and m['governa'].startswith('pilar')


def test_armadura_minima_flexao_governa_com_fck_alto():
    """fck 90 (fctk,sup maior) numa estaca pequena: o mínimo de flexão pode passar de 0,4 %."""
    m = S.armadura_minima(.30, 6, 10., .03, 5., 90., 500., 1.4, 1.15)
    assert m['As_min'] == max(m['As_flex'], m['As_pilar'])
    r = S.mrd_pior(.30, 6, 10., .03, 5., 90., 500., 1.4, 1.15, A_barra=m['As_flex_md'] / 6)
    assert _ap(r['MRd'], m['Md_min'], 1e-5)


def test_armadura_maxima():
    Ac = math.pi * .36 / 4
    assert _ap(S.armadura_maxima(.60), .04 * Ac, 1e-12) and _ap(S.armadura_maxima(.60), 113.10e-4, 1e-4)
    assert _ap(S.armadura_maxima(.60, com_emendas=True), 226.19e-4, 1e-4)
    # 16 Ø25 em D = 0,40: 78,54 cm² > 4 %·1256,6 = 50,27 cm²
    r = S.dimensionar_flexao(50., .40, 16, 25., .05, 6.3, **C30)
    ck = {c['verificacao']: c for c in r['checks']}
    assert ck['Armadura máxima']['estado'] == EST.NAO_ATENDE
    assert _ap(ck['Armadura máxima']['limite'], 50.27e-4, 1e-3)


def test_armadura_minima_nao_atende():
    # 6 Ø16 = 12,06 cm² ≥ 11,31 atende; 6 Ø12,5 = 7,36 cm² não
    ok = S.dimensionar_flexao(10., .60, 6, 16., .075, 6.3, **C30)
    nok = S.dimensionar_flexao(10., .60, 6, 12.5, .075, 6.3, **C30)
    f = lambda r: {c['verificacao']: c for c in r['checks']}['Armadura mínima']['estado']
    assert f(ok) == EST.ATENDE and f(nok) == EST.NAO_ATENDE


# --------------------------------------------------------------------- detalhamento
def _det(*a, **k):
    return {c['verificacao']: c for c in S.detalhamento(*a, **k)}


def test_detalhamento_caso1_atende():
    d = _det(.60, 8, 16., .075, 6.3)
    assert all(c['estado'] == EST.ATENDE for c in d.values())
    assert _ap(d['Detalhamento — espaçamento livre mínimo']['valor'], .14526, 1e-4)
    assert _ap(d['Detalhamento — espaçamento livre mínimo']['limite'], .020, 1e-12)
    assert _ap(d['Detalhamento — espaçamento máximo']['limite'], .40, 1e-12)
    assert _ap(d['Detalhamento — Ø longitudinal']['limite'], 75., 1e-12)


def test_detalhamento_nao_atende():
    assert _det(.60, 5, 16., .075, 6.3)['Detalhamento — nº de barras']['estado'] == EST.NAO_ATENDE
    assert _det(.60, 8, 8., .075, 6.3)['Detalhamento — Ø longitudinal']['estado'] == EST.NAO_ATENDE
    # D = 0,18, Ø25: D/8 = 22,5 mm < 25
    assert _det(.18, 6, 25., .03, 6.3)['Detalhamento — Ø longitudinal']['estado'] == EST.NAO_ATENDE
    # D = 0,40, 20 Ø20: r_s = 0,1087, corda = 2·0,1087·sen 9° = 0,03401, livre = 0,01401 < 0,020
    d = _det(.40, 20, 20., .075, 6.3)['Detalhamento — espaçamento livre mínimo']
    assert d['estado'] == EST.NAO_ATENDE and _ap(d['valor'], .01401, 1e-3)
    # D = 1,20, 6 Ø20: r_s = 0,6 − 0,075 − 0,0063 − 0,01 = 0,5087; arco = 2π·0,5087/6 = 0,5327 > 0,40
    d = _det(1.20, 6, 20., .075, 6.3)['Detalhamento — espaçamento máximo']
    assert d['estado'] == EST.NAO_ATENDE and _ap(d['valor'], .5327, 1e-3)
    # 2·D governa o máximo só com D < 0,20 (não é estaca usual): D = 0,15 → 2·D = 0,30
    assert _ap(S.espacamento_eixos_maximo(.15), .30, 1e-12)


def test_espacamento_livre_com_agregado():
    """1,2·dmáx: brita 1 (19 mm) → 22,8 mm; brita 2 (25 mm) → 30 mm; Ø32 → 32 mm."""
    assert _ap(S.espacamento_livre_minimo(16.), .020, 1e-12)
    assert _ap(S.espacamento_livre_minimo(25.), .025, 1e-12)
    assert _ap(S.espacamento_livre_minimo(16., .019), .0228, 1e-12)
    assert _ap(S.espacamento_livre_minimo(16., .025), .030, 1e-12)
    assert _ap(S.espacamento_livre_minimo(32., .019), .032, 1e-12)
    # D = 0,40, 18 Ø16: r_s = 0,1107, corda = 2·0,1107·sen 10° = 0,038446, livre = 0,022446 m:
    # atende sem agregado (20 mm) e não atende com brita 1 (22,8 mm)
    a = _det(.40, 18, 16., .075, 6.3)['Detalhamento — espaçamento livre mínimo']
    b = _det(.40, 18, 16., .075, 6.3, d_agregado=.019)['Detalhamento — espaçamento livre mínimo']
    assert _ap(a['valor'], .022446, 1e-3)
    assert a['estado'] == EST.ATENDE and b['estado'] == EST.NAO_ATENDE


# --------------------------------------------------------------------- dimensionar e sugerir
def test_dimensionar_flexao_caso1():
    r = S.dimensionar_flexao(150., .60, 8, 16., .075, 6.3, **C30)
    assert r['estado'] == EST.ATENDE and r['sugestao'] is None and _ap(r['MRd'], 156.23, 5e-4)
    assert len(r['checks']) == 8
    for c in r['checks']:
        assert {'elemento', 'verificacao', 'estado', 'valor', 'limite', 'detalhe', 'fonte',
                'memoria'} <= set(c) and c['elemento'] == 'estaca'
    # o sinal de Md não importa (seção duplamente simétrica)
    assert S.dimensionar_flexao(-150., .60, 8, 16., .075, 6.3, **C30)['estado'] == EST.ATENDE
    r = S.dimensionar_flexao(160., .60, 8, 16., .075, 6.3, **C30)
    assert r['estado'] == EST.NAO_ATENDE and r['checks'][0]['estado'] == EST.NAO_ATENDE
    s = r['sugestao']
    assert s is not None and s['MRd'] >= 160. and r['checks'][0]['sugestao'] is s


def test_sugestao_minima_por_enumeracao_a_mao():
    """Md = 100 kN·m, caso 1 (As,mín = 11,31 cm² governa): com Ø ≤ 4·6,3 = 25,2 mm (espiral),
    as menores áreas ≥ 11,31 cm² por bitola são 15 Ø10 = 11,78; 10 Ø12,5 = 12,27; 6 Ø16 = 12,06;
    6 Ø20 = 18,85; 6 Ø25 = 29,45 → 15 Ø10 (menor área), se MRd(15 Ø10) ≥ 100 e o espaçamento
    passar (r_s = 0,2137, livre = 2·0,2137·sen 12° − 0,010 = 0,0789 m ≥ 20 mm)."""
    s = S.sugerir_armadura(100., .60, .075, 6.3, **C30)
    assert s['n'] == 15 and s['diameter'] == 10. and _ap(s['As'], 15 * S.area_barra(10.), 1e-12)
    xm = _x_mao(.6, .075, 6.3, 15, 10., 0.)
    xb = _x_mao(.6, .075, 6.3, 15, 10., math.pi / 15)
    Mm = min(_secao_mao(.6, .075, 6.3, 15, 10., 0., xm)[1],
             _secao_mao(.6, .075, 6.3, 15, 10., math.pi / 15, xb)[1])
    assert Mm >= 100. and _ap(s['MRd'], Mm, 1e-5)
    # espiral 5 mm: Ø ≤ 20 mm na sugestão (18.4.3) — nenhuma Ø25/Ø32 sugerida
    s = S.sugerir_armadura(200., .60, .075, 5., **C30)
    assert s is not None and s['diameter'] <= 20.


def test_sugestao_impossivel():
    # D = 0,30 com Md enorme: nenhuma armadura ≤ 4 % atende à flexão (MRd < Md)
    assert S.sugerir_armadura(5000., .30, .05, 6.3, **C30) is None


# --------------------------------------------------------------------- caso 4: adimensional
def test_semelhanca_adimensional():
    """μ = MRd/(Ac·D·fcd) e ω = As·fyd/(Ac·fcd) independem da escala (base dos ábacos)."""
    a = S.dimensionar_flexao(0., .60, 8, 16., .075, 6.3, **C30)
    b = S.dimensionar_flexao(0., 1.20, 8, 32., .15, 12.6, **C30)
    assert _ap(b['MRd'], 8 * a['MRd'], 1e-6)
    assert _ap(b['mu'], a['mu'], 1e-6) and _ap(b['omega'], a['omega'], 1e-9)
    assert _ap(b['mrd']['critico']['x'], 2 * a['mrd']['critico']['x'], 1e-6)
    # caso 1: μ = 156,23/(0,282743·0,60·21 428,6) = 0,04297; ω = 16,085e-4·434 783/(0,282743·21 428,6)
    # = 0,11542
    assert _ap(a['mu'], 156.23 / (.282743 * .6 * 21428.57), 1e-3)
    assert _ap(a['omega'], 8 * S.area_barra(16.) * 434782.6 / (.282743 * 21428.57), 1e-5)


# --------------------------------------------------------------------- trecho
def _trecho():
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    s['criteria']['cortina']['origem_Mk_Vk'] = 'A'   # 8.34 (D-146): Md do caso C, Mk pela D-67; oráculo intacto
    s['cortina'].update(tipo='JUSTAPOSTA', s=0.60)
    # espiral Ø6,3 c/15 (padrão anterior ao item 8.20a, D-111) = a do caso 1 (MRd 156,23)
    s['cortina']['armadura']['espiral'] = dict(diameter=6.3, passo=0.15)
    s['cortina']['armadura']['cobrimento'] = .075   # 8.37e (D-155): o do caso 1 (padrão anterior)
    return P.validate(p)['segments'][0]


def test_trecho_md_dos_esforcos_e_armadura_do_bloco():
    """Caso C de test_cortina_esforcos.py: Md = 166,926 kN·m/estaca > MRd(8 Ø16) = 156,23 →
    Não atende, com sugestão."""
    s = _trecho()
    # item 8.13: sem fck/γc dados o trecho usa os limites do processo executivo (hélice: γc 2,7 —
    # test_cortina_processo.py); aqui fck/γc dos materiais são passados pelo gancho (C30, γc 1,4)
    mat = dict(fck=s['materials']['fck'], gamma_c=s['materials']['gamma_c'])
    r = S.flexao_trecho(s, **mat)
    # item 8.37e (D-155): flexo-compressão com o N do peso próprio — o oráculo 156,23 é o MRd com N = 0
    m, c = s['materials'], s['cortina']
    arg = (c['D'], 8, 16., .075, 6.3, mat['fck'], m['fyk'], mat['gamma_c'], m['gamma_s'])
    assert _ap(r['Md'], 166.926, 1e-4) and _ap(S.mrd_pior(*arg)['MRd'], 156.23, 5e-4)
    assert r['normal']['N'] > 0 and _ap(r['MRd'], S.mrd_pior(*arg, N=r['normal']['N'])['MRd'], 1e-9)
    assert r['estado'] == EST.NAO_ATENDE and r['sugestao']['MRd'] >= r['Md']
    # gancho do item 8.13: fck/γc substituídos (fck 40 → MRd maior)
    r40 = S.flexao_trecho(s, fck=40., gamma_c=mat['gamma_c'])
    assert r40['MRd'] > r['MRd']
    r_gc = S.flexao_trecho(s, fck=mat['fck'], gamma_c=1.6)
    assert r_gc['MRd'] < r['MRd']
    # armadura do bloco: 10 Ø16
    s['cortina']['armadura']['n'] = 10
    r10 = S.flexao_trecho(s, esf=ES.esforcos_trecho(s), **mat)
    assert r10['MRd'] > r['MRd'] and r10['As'] == pytest.approx(10 * S.area_barra(16.))


def test_trecho_sem_esforcos_nao_verificado():
    s = _trecho()
    esf = types.SimpleNamespace(estado=EST.NAO_VERIFICADO, estaca=None, mensagem='sem ficha.')
    r = S.flexao_trecho(s, esf=esf)
    assert r['estado'] == EST.NAO_VERIFICADO and r['checks'][0]['estado'] == EST.NAO_VERIFICADO
