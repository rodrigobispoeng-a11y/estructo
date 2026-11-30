"""VI.2 — pilares, camada C1 do plano de validação independente: norma como oráculo, com testes de fronteira.

Cada limite é testado dos dois lados e no próprio limite (plano, C1): um pouco abaixo, exatamente no limite e um pouco
acima. As contas são feitas à mão no próprio teste, só com a NBR 6118:2023 com a Emenda 1:2026 (a ficha de cada item
está em `docs/validacao/matriz-normativa/NBR-6118.md`). Nenhum valor esperado vem do código.

Itens: 11.3.3.4.3 (M1d,mín), 13.2.3 (γn e dimensões mínimas), 15.8.1 (λ ≤ 200 e γn1), 15.8.2 (αb, λ1 e a dispensa),
15.8.3.1 e 15.8.3.2 (λ > 90 e λ > 140), 15.8.3.3.2 (curvatura aproximada, limite de 1/r), 17.3.5.3.1 (As,mín),
17.3.5.3.2 (As,máx) e 18.4.2.1 (bitolas).
"""
from __future__ import annotations

import math

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.pilares.dimensoes import DimensaoInsuficiente, gama_n, verificar_dimensoes
from estructo.pilares.esbeltez import (
    CASO_D_QUALQUER_EXTREMO,
    alfa_b,
    analisar_direcao,
    gama_n1,
    lambda_1,
    momento_minimo,
)
from estructo.pilares.pilar_padrao import ForaDoDominio, curvatura_aproximada
from estructo.pilares.verificacao import verificar_arranjo

EPS = 1e-6                      # passo "um pouco abaixo / um pouco acima" (adimensional ou na unidade do limite)
FCD = 25_000 / 1.4              # kPa, C25
FYD = 500_000 / 1.15            # kPa, CA-50


def _tres(limite: float, passo: float = EPS) -> tuple[float, float, float]:
    return limite - passo, limite, limite + passo


# ------------------------------------------------------------------------------------------- 11.3.3.4.3
@pytest.mark.norma("NBR 6118", "11.3.3.4.3", fronteira=True)
def test_m1d_min_substitui_o_momento_real_so_abaixo_do_minimo():
    """M1d,mín = Nd·(0,015 + 0,03·h), h em m. Nd = 800 kN, h = 0,30 m: 800·(0,015 + 0,009) = 19,2 kN·m.
    O M1d,A usado na 2ª ordem é o maior entre o real e o mínimo: abaixo do mínimo vale o mínimo; no limite e acima,
    o real. O e1 do λ1 usa sempre o momento real (15.8.2)."""
    nd, h = 800.0, 0.30
    m_min = 800.0 * (0.015 + 0.03 * 0.30)
    assert m_min == pytest.approx(19.2)
    assert momento_minimo(nd, h) == pytest.approx(m_min, rel=1e-12)
    inercia, area = 0.20 * h ** 3 / 12.0, 0.20 * h
    for m_real in _tres(m_min, 1e-6):
        r = analisar_direcao(nd=nd, m_topo=m_real, m_base=m_real, h=h, inercia=inercia, area=area, le=2.8, fcd=FCD)
        assert r.m1d_min == pytest.approx(m_min, rel=1e-12)
        assert r.m1d_a == pytest.approx(max(m_real, m_min), rel=1e-12)
        assert r.e1_sobre_h == pytest.approx(m_real / nd / h, rel=1e-12)


@pytest.mark.norma("NBR 6118", "11.3.3.4.3", fronteira=True)
def test_m1d_min_coeficientes_menores_que_os_da_norma_sao_recusados():
    """Os critérios só podem aumentar a = 0,015 m e b = 0,03 (o mínimo da norma é piso)."""
    assert momento_minimo(1000.0, 0.20, (0.015, 0.03)) == pytest.approx(1000.0 * 0.021)
    assert momento_minimo(1000.0, 0.20, (0.015 + EPS, 0.03)) == pytest.approx(1000.0 * (0.021 + EPS))
    with pytest.raises(ValueError):
        momento_minimo(1000.0, 0.20, (0.015 - 1e-6, 0.03))
    with pytest.raises(ValueError):
        momento_minimo(1000.0, 0.20, (0.015, 0.03 - 1e-6))


# ------------------------------------------------------------------------------------------- 13.2.3
@pytest.mark.norma("NBR 6118", "13.2.3", fronteira=True)
def test_gama_n_nas_fronteiras_de_19_e_14_cm():
    """Tabela 13.1: γn = 1 para b ≥ 19 cm; γn = 1,95 − 0,05·b (b em cm) de 14 a 19 cm; b < 14 cm não é permitido.
    b = 19 cm: 1,95 − 0,95 = 1,00 (contínuo); b = 14 cm: 1,95 − 0,70 = 1,25."""
    abaixo, no, acima = _tres(0.19, 1e-4)
    assert gama_n(abaixo) == pytest.approx(1.95 - 0.05 * 18.99, rel=1e-9)
    assert gama_n(abaixo) > 1.0
    assert gama_n(no) == 1.0
    assert gama_n(acima) == 1.0
    abaixo, no, acima = _tres(0.14, 1e-4)
    with pytest.raises(DimensaoInsuficiente):
        gama_n(abaixo)
    assert gama_n(no) == pytest.approx(1.25, rel=1e-12)
    assert gama_n(acima) == pytest.approx(1.95 - 0.05 * 14.01, rel=1e-9)


@pytest.mark.norma("NBR 6118", "13.2.3", fronteira=True)
def test_area_minima_de_360_cm2():
    """Área da seção ≥ 360 cm² (0,036 m²)."""
    abaixo, no, acima = _tres(0.036, 1e-7)
    with pytest.raises(DimensaoInsuficiente):
        verificar_dimensoes(0.20, abaixo)
    assert verificar_dimensoes(0.20, no).gama_n == 1.0
    assert verificar_dimensoes(0.20, acima).gama_n == 1.0


# ------------------------------------------------------------------------------------------- 15.8.2
@pytest.mark.norma("NBR 6118", "15.8.2", fronteira=True)
def test_alfa_b_limite_inferior_040():
    """Caso a): αb = 0,60 + 0,40·MB/MA, com 0,40 ≤ αb ≤ 1,0. O limite 0,40 é atingido em MB/MA = −0,5.
    MA = 100: MB = −50 dá exatamente 0,40; MB = −50 − δ fica no limite (0,40); MB = −50 + δ dá 0,40 + 0,004·δ."""
    d = 1e-3
    assert alfa_b(100.0, -50.0 - d) == pytest.approx(0.40, abs=1e-12)
    assert alfa_b(100.0, -50.0) == pytest.approx(0.40, abs=1e-12)
    assert alfa_b(100.0, -50.0 + d) == pytest.approx(0.40 + 0.40 * d / 100.0, abs=1e-12)


@pytest.mark.norma("NBR 6118", "15.8.2", fronteira=True)
def test_alfa_b_limite_superior_100():
    """MB/MA = 1 (momentos iguais, mesma face) dá 0,60 + 0,40 = 1,0; |MB| > |MA| troca os papéis, então a fórmula
    nunca passa de 1. Logo abaixo de MB = MA: 1 − 0,004·δ."""
    d = 1e-3
    assert alfa_b(100.0, 100.0 - d) == pytest.approx(1.0 - 0.40 * d / 100.0, abs=1e-12)
    assert alfa_b(100.0, 100.0) == pytest.approx(1.0, abs=1e-12)
    assert alfa_b(100.0, 100.0 + d) == pytest.approx(0.60 + 0.40 * 100.0 / (100.0 + d), abs=1e-12)


@pytest.mark.norma("NBR 6118", "15.8.2", fronteira=True)
def test_alfa_b_caso_d_momento_abaixo_do_minimo():
    """Caso d): momentos de extremidade menores que o M1d,mín dão αb = 1. Com M1d,mín = 30, MA = 30 − δ (abaixo)
    dá 1; MA = 30 (não é menor) e MA = 30 + δ voltam à fórmula: MB = −15 → 0,60 − 0,40·15/30 = 0,40 (≈ no limite).
    Leitura conservadora (qualquer extremo abaixo, D-227): MB = −15 < 30 dá 1 em todos os três."""
    m_min, d = 30.0, 1e-6
    assert alfa_b(30.0 - d, -15.0, m_minimo=m_min) == 1.0
    assert alfa_b(30.0, -15.0, m_minimo=m_min) == pytest.approx(0.60 - 0.40 * 15.0 / 30.0, abs=1e-12)
    assert alfa_b(30.0 + d, -15.0, m_minimo=m_min) == pytest.approx(max(0.40, 0.60 - 0.40 * 15.0 / (30.0 + d)),
                                                                     abs=1e-12)
    for ma in _tres(30.0, d):
        assert alfa_b(ma, -15.0, m_minimo=m_min, caso_d=CASO_D_QUALQUER_EXTREMO) == 1.0


@pytest.mark.norma("NBR 6118", "15.8.2", fronteira=True)
def test_lambda_1_limites_35_e_90():
    """λ1 = (25 + 12,5·e1/h)/αb, com 35 ≤ λ1 ≤ 90.
    αb = 1: a fórmula dá 35 em e1/h = 0,8 (25 + 10). Abaixo: 35 (piso); no limite: 35; acima: 35 + 12,5·δ.
    αb = 0,40: a fórmula dá 90 em e1/h = (90·0,40 − 25)/12,5 = 0,88. Abaixo: 90 − 12,5·δ/0,4; no: 90; acima: 90."""
    d = 1e-4
    assert lambda_1(0.8 - d, 1.0) == pytest.approx(35.0, abs=1e-12)
    assert lambda_1(0.8, 1.0) == pytest.approx(35.0, abs=1e-12)
    assert lambda_1(0.8 + d, 1.0) == pytest.approx(35.0 + 12.5 * d, abs=1e-9)
    e_lim = (90.0 * 0.40 - 25.0) / 12.5
    assert e_lim == pytest.approx(0.88)
    assert lambda_1(e_lim - d, 0.40) == pytest.approx(90.0 - 12.5 * d / 0.40, abs=1e-9)
    assert lambda_1(e_lim, 0.40) == pytest.approx(90.0, abs=1e-9)
    assert lambda_1(e_lim + d, 0.40) == pytest.approx(90.0, abs=1e-12)


@pytest.mark.norma("NBR 6118", "15.8.2", fronteira=True)
def test_dispensa_da_2a_ordem_exige_lambda_menor_que_lambda_1():
    """Dispensa só com λ < λ1 (desigualdade estrita). Pilar sem momento de 1ª ordem: e1 = 0, αb = 1 (caso d, MA
    abaixo do mínimo), λ1 = máx(25; 35) = 35. Seção 20 × 20 cm: i = h/√12, ℓe = 35·i dá λ = 35 exatamente."""
    h = 0.20
    inercia, area = h ** 4 / 12.0, h * h
    i = h / math.sqrt(12.0)
    for le, dispensa in ((35.0 * i * (1 - 1e-9), True), (35.0 * i, False), (35.0 * i * (1 + 1e-9), False)):
        r = analisar_direcao(nd=500.0, m_topo=0.0, m_base=0.0, h=h, inercia=inercia, area=area, le=le, fcd=FCD)
        assert r.lambda_1 == pytest.approx(35.0, abs=1e-12)
        assert r.alfa_b == 1.0
        assert r.dispensa is dispensa, (le / i, r.lam)


# ------------------------------------------------------------------------------------------- 15.8.1 e 15.8.3
@pytest.mark.norma("NBR 6118", "15.8.1", fronteira=True)
def test_esbeltez_maxima_200_e_gama_n1_acima_de_140():
    """15.8.1 (Emenda 1:2026): λ ≤ 200, salvo Nd < 0,10·fcd·Ac; γn1 = 1 + (λ − 140)/140 para λ > 140 (1 até 140).
    Seção 20 × 20 cm, i = 0,20/√12 = 0,05774 m."""
    h = 0.20
    inercia, area = h ** 4 / 12.0, h * h
    i = h / math.sqrt(12.0)
    nd_alto = 0.10 * FCD * area * 2.0          # 2× o limite de "pouco comprimido": λ > 200 não admitido
    nd_baixo = 0.10 * FCD * area * 0.5         # pouco comprimido: admitido acima de 200
    for lam, ok in ((200.0 * (1 - 1e-9), True), (200.0, True), (200.0 * (1 + 1e-9), False)):
        r = analisar_direcao(nd=nd_alto, m_topo=0.0, m_base=0.0, h=h, inercia=inercia, area=area, le=lam * i, fcd=FCD)
        assert r.esbeltez_admissivel is ok
        r = analisar_direcao(nd=nd_baixo, m_topo=0.0, m_base=0.0, h=h, inercia=inercia, area=area, le=lam * i,
                             fcd=FCD)
        assert r.esbeltez_admissivel is True
    assert gama_n1(140.0 - 1e-6) == 1.0
    assert gama_n1(140.0) == pytest.approx(1.0, abs=1e-15)
    assert gama_n1(140.0 + 1.4) == pytest.approx(1.01, rel=1e-12)
    assert gama_n1(200.0) == pytest.approx(1.0 + 60.0 / 140.0, rel=1e-12)


@pytest.mark.norma("NBR 6118", "15.8.3.1", fronteira=True)
def test_fluencia_obrigatoria_acima_de_90():
    """15.8.3.1: λ > 90 obriga a considerar a fluência (90 exato não obriga)."""
    h = 0.20
    inercia, area = h ** 4 / 12.0, h * h
    i = h / math.sqrt(12.0)
    for lam, exige in ((90.0 * (1 - 1e-9), False), (90.0, False), (90.0 * (1 + 1e-9), True)):
        r = analisar_direcao(nd=500.0, m_topo=0.0, m_base=0.0, h=h, inercia=inercia, area=area, le=lam * i, fcd=FCD)
        assert r.exige_fluencia is exige


@pytest.mark.norma("NBR 6118", "15.8.3.2", fronteira=True)
def test_metodo_geral_obrigatorio_acima_de_140():
    """15.8.3.2: λ > 140 obriga o método geral (140 exato não obriga)."""
    h = 0.20
    inercia, area = h ** 4 / 12.0, h * h
    i = h / math.sqrt(12.0)
    for lam, exige in ((140.0 * (1 - 1e-9), False), (140.0, False), (140.0 * (1 + 1e-9), True)):
        r = analisar_direcao(nd=500.0, m_topo=0.0, m_base=0.0, h=h, inercia=inercia, area=area, le=lam * i, fcd=FCD)
        assert r.exige_metodo_geral is exige


# ------------------------------------------------------------------------------------------- 15.8.3.3.2
@pytest.mark.norma("NBR 6118", "15.8.3.3.2", fronteira=True)
def test_curvatura_aproximada_limite_de_1_sobre_r_em_nu_05():
    """1/r = 0,005/[h·(ν + 0,5)] ≤ 0,005/h: o teto vale para ν ≤ 0,5. Seção 20 × 20 cm, C25, ℓe = 3 m.
    ν = Nd/(Ac·fcd): Nd = 0,5·Ac·fcd = 0,5·0,04·17 857,14 = 357,14 kN dá ν = 0,5 exato.
    M2 = Nd·ℓe²/10·1/r; Md,tot = αb·M1d,A + M2 (αb = 1, M1d,A = 10 kN·m)."""
    h, le, ac = 0.20, 3.0, 0.04
    nd_lim = 0.5 * ac * FCD
    for fator in (1 - 1e-6, 1.0, 1 + 1e-6):
        nd = nd_lim * fator
        nu = nd / (ac * FCD)
        k = min(0.005 / (h * (nu + 0.5)), 0.005 / h)
        r = curvatura_aproximada(nd=nd, h=h, ac=ac, fcd=FCD, le=le, lam=le * math.sqrt(12) / h, m1d_a=10.0,
                                 alfa_b=1.0)
        assert r.nu == pytest.approx(nu, rel=1e-12)
        assert r.curvatura == pytest.approx(k, rel=1e-12)
        assert r.m2 == pytest.approx(nd * le * le / 10.0 * k, rel=1e-12)
        assert r.md_tot == pytest.approx(10.0 + nd * le * le / 10.0 * k, rel=1e-12)
    # abaixo de ν = 0,5 a curvatura fica no teto 0,005/h = 0,025 1/m
    r = curvatura_aproximada(nd=nd_lim * 0.5, h=h, ac=ac, fcd=FCD, le=le, lam=52.0, m1d_a=10.0, alfa_b=1.0)
    assert r.curvatura == pytest.approx(0.025, rel=1e-12)


@pytest.mark.norma("NBR 6118", "15.8.3.3.2", fronteira=True)
def test_curvatura_aproximada_so_ate_lambda_90():
    """15.8.3.3.1: o pilar-padrão com curvatura aproximada vale até λ = 90 (inclusive)."""
    kw = dict(nd=400.0, h=0.20, ac=0.04, fcd=FCD, le=3.0, m1d_a=10.0, alfa_b=1.0)
    curvatura_aproximada(lam=90.0 - 1e-9, **kw)
    curvatura_aproximada(lam=90.0, **kw)
    with pytest.raises(ForaDoDominio):
        curvatura_aproximada(lam=90.0 + 1e-9, **kw)


# ------------------------------------------------------------------------------------------- 17.3.5.3
def _secao_quatro_barras(b: float, h: float, bitola_mm: float, fck: float = 25.0) -> SecaoConcreto:
    c = 0.04
    return SecaoConcreto.retangular(Concreto(fck), b, h, [Barra(sx * (b / 2 - c), sy * (h / 2 - c), bitola_mm)
                                                          for sx in (-1, 1) for sy in (-1, 1)])


def _item(verifs, item):
    return next(v for v in verifs if v.item == item)


def _bitola_para_area(as_total_m2: float, n: int) -> float:
    return math.sqrt(4.0 * as_total_m2 / n / math.pi) * 1000.0


@pytest.mark.norma("NBR 6118", "17.3.5.3.1", fronteira=True)
def test_as_min_0004_ac_na_fronteira():
    """As,mín = máx(0,15·Nd/fyd; 0,004·Ac). Seção 30 × 30 cm: 0,004·0,09 = 3,6 cm². Nd pequeno (100 kN:
    0,15·100/434 783 = 0,345 cm²) → vale 0,4 %·Ac. Quatro barras com área total 3,6 cm²·(1 ± δ)."""
    b = h = 0.30
    as_lim = 0.004 * b * h
    assert 0.15 * 100.0 / FYD < as_lim
    for fator, ok in ((1 - 1e-6, False), (1.0, True), (1 + 1e-6, True)):
        s = _secao_quatro_barras(b, h, _bitola_para_area(as_lim * fator, 4))
        v = _item(verificar_arranjo(s, [("c", 100.0, 0.0, 0.0)], aproveitamento=False), "17.3.5.3.1")
        assert v.limite == pytest.approx(as_lim, rel=1e-12)
        assert v.ok is ok


@pytest.mark.norma("NBR 6118", "17.3.5.3.1", fronteira=True)
def test_as_min_015_nd_fyd_na_fronteira():
    """O termo 0,15·Nd/fyd passa a valer quando supera 0,004·Ac: Nd* = 0,004·Ac·fyd/0,15. Seção 30 × 30:
    Nd* = 0,004·0,09·434 783/0,15 = 1 043,5 kN. Com Nd = 1,5·Nd*: As,mín = 0,15·Nd/fyd = 5,4 cm²."""
    b = h = 0.30
    nd_star = 0.004 * b * h * FYD / 0.15
    assert nd_star == pytest.approx(1043.478, rel=1e-6)
    for nd in (nd_star * (1 - 1e-9), nd_star, nd_star * (1 + 1e-9)):
        s = _secao_quatro_barras(b, h, 16.0)
        v = _item(verificar_arranjo(s, [("c", nd, 0.0, 0.0)], aproveitamento=False), "17.3.5.3.1")
        assert v.limite == pytest.approx(max(0.15 * nd / FYD, 0.004 * b * h), rel=1e-12)
    nd = 1.5 * nd_star
    as_lim = 0.15 * nd / FYD
    assert as_lim == pytest.approx(5.4e-4, rel=1e-9)
    for fator, ok in ((1 - 1e-6, False), (1.0, True), (1 + 1e-6, True)):
        s = _secao_quatro_barras(b, h, _bitola_para_area(as_lim * fator, 4))
        assert _item(verificar_arranjo(s, [("c", nd, 0.0, 0.0)], aproveitamento=False), "17.3.5.3.1").ok is ok


@pytest.mark.norma("NBR 6118", "17.3.5.3.2", fronteira=True)
def test_as_max_8_por_cento_inclusive_na_emenda():
    """As,máx = 8 %·Ac, contando a sobreposição nas emendas (2·As). Seção 30 × 30: 72 cm²; com emenda, As ≤ 36 cm².
    Quatro barras de mesma área (bitola fora da série comercial só para cair no limite; φ ≤ 50 mm no núcleo)."""
    b = h = 0.30
    lim = 0.08 * b * h
    for fator, ok in ((1 - 1e-6, True), (1.0, True), (1 + 1e-6, False)):
        s = _secao_quatro_barras(b, h, _bitola_para_area(lim * fator, 4))
        assert _item(verificar_arranjo(s, [("c", 100.0, 0.0, 0.0)], aproveitamento=False), "17.3.5.3.2").ok is ok
        s = _secao_quatro_barras(b, h, _bitola_para_area(lim / 2.0 * fator, 4))
        v = _item(verificar_arranjo(s, [("c", 100.0, 0.0, 0.0)], aproveitamento=False, emenda_traspasse=True),
                  "17.3.5.3.2")
        assert v.ok is ok


# ------------------------------------------------------------------------------------------- 18.4.2.1
@pytest.mark.norma("NBR 6118", "18.4.2.1", fronteira=True)
def test_bitola_longitudinal_entre_10_mm_e_b_sobre_8():
    """10 mm ≤ φ ≤ bmín/8. Seção 16 × 40 cm (bmín = 160 mm → φ ≤ 20 mm)."""
    for phi, ok in ((10.0 - 1e-6, False), (10.0, True), (10.0 + 1e-6, True)):
        s = _secao_quatro_barras(0.30, 0.30, phi)
        assert _item(verificar_arranjo(s, [("c", 100.0, 0.0, 0.0)], aproveitamento=False), "18.4.2.1 (φ mín)").ok is ok
    for phi, ok in ((20.0 - 1e-6, True), (20.0, True), (20.0 + 1e-6, False)):
        s = _secao_quatro_barras(0.16, 0.40, phi)
        v = _item(verificar_arranjo(s, [("c", 100.0, 0.0, 0.0)], aproveitamento=False), "18.4.2.1 (φ máx)")
        assert v.limite == pytest.approx(20.0, rel=1e-12)
        assert v.ok is ok


# ------------------------------------------------------------------------------------------- 8.2.10.1
@pytest.mark.norma("NBR 6118", "8.2.10.1", fronteira=True)
def test_eta_c_e_eps_c2_nas_fronteiras_de_40_e_50_mpa():
    """ηc = 1 até 40 MPa e (40/fck)^(1/3) acima (contínuo em 40); εc2 = 2 ‰ até 50 MPa e
    2 ‰ + 0,085 ‰·(fck − 50)^0,53 acima; εcu = 3,5 ‰ até 50 MPa e 2,6 ‰ + 35 ‰·[(90 − fck)/100]^4 acima (contínuos
    em 50: 2,6 + 35·0,4^4 = 3,496 ‰, a norma arredonda para 3,5 no grupo I)."""
    d = 1e-6
    assert Concreto(40.0 - d).eta_c == 1.0
    assert Concreto(40.0).eta_c == 1.0
    assert Concreto(40.0 + d).eta_c == pytest.approx((40.0 / (40.0 + d)) ** (1 / 3), rel=1e-12)
    assert Concreto(40.0 + d).eta_c < 1.0
    assert Concreto(50.0 - d).eps_c2 == pytest.approx(0.002, rel=1e-12)
    assert Concreto(50.0).eps_c2 == pytest.approx(0.002, rel=1e-12)
    assert Concreto(50.0 + d).eps_c2 == pytest.approx(0.002 + 0.000085 * d ** 0.53, rel=1e-9)
    assert Concreto(50.0).eps_cu == pytest.approx(0.0035, rel=1e-12)
    assert Concreto(50.0 + d).eps_cu == pytest.approx(0.0026 + 0.035 * ((90.0 - 50.0 - d) / 100.0) ** 4, rel=1e-9)
