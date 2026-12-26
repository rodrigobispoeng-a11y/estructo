"""U.5 — esbeltez, dispensa da 2ª ordem local e momentos mínimos (NBR 6118:2023 + Emenda 1:2026).

Oráculos: norma aplicada à mão no próprio teste (D-235), com as contas escritas por extenso.
"""
import math

import pytest

from estructo.pilares.esbeltez import (CASO_D_MAIOR_EXTREMO, CASO_D_QUALQUER_EXTREMO, alfa_b, analisar_direcao, comprimento_equivalente, envoltoria_minima,
                                       gama_n1, lambda_1, momento_minimo)

FCD = 30_000 / 1.4      # kPa


def test_comprimento_equivalente_15_6():
    # ℓ0 = 2,60 m entre faces, h = 0,20 m, ℓ = 3,00 m entre eixos: min(2,80; 3,00) = 2,80
    assert comprimento_equivalente(2.60, 0.20, 3.00) == pytest.approx(2.80)
    # viga alta: ℓ0 + h = 2,40 + 0,70 = 3,10 > ℓ = 3,00
    assert comprimento_equivalente(2.40, 0.70, 3.00) == pytest.approx(3.00)
    assert comprimento_equivalente(2.60, 0.20, 3.00, balanco=True) == pytest.approx(6.00)


def test_momento_minimo_e_envoltoria():
    # Nd = 1000 kN, h = 0,20: 1000·(0,015 + 0,006) = 21 kN·m; h = 0,50: 1000·0,030 = 30 kN·m
    assert momento_minimo(1000.0, 0.20) == pytest.approx(21.0)
    assert momento_minimo(-1000.0, 0.50) == pytest.approx(30.0)
    pts = envoltoria_minima(30.0, 21.0, n_pontos=8)
    assert pts[0] == pytest.approx((30.0, 0.0))
    assert pts[2] == pytest.approx((0.0, 21.0), abs=1e-12)
    for mx, my in pts:
        assert (mx / 30.0) ** 2 + (my / 21.0) ** 2 == pytest.approx(1.0)


def test_alfa_b_casos():
    # a) curvatura simples: MA = 40, MB = 20 (mesma face) → 0,6 + 0,4·0,5 = 0,80
    assert alfa_b(40.0, 20.0) == pytest.approx(0.80)
    # dupla curvatura: MB = −20 → 0,6 − 0,2 = 0,40; MB = −40 → 0,2 → limitado a 0,40
    assert alfa_b(40.0, -20.0) == pytest.approx(0.40)
    assert alfa_b(-40.0, 40.0) == pytest.approx(0.40)
    # a função escolhe MA pelo maior valor absoluto
    assert alfa_b(20.0, 40.0) == pytest.approx(0.80)
    # momentos iguais na mesma face → 1,0
    assert alfa_b(30.0, 30.0) == pytest.approx(1.0)
    # b), c) e d)
    assert alfa_b(40.0, -20.0, cargas_transversais=True) == 1.0
    assert alfa_b(40.0, -20.0, balanco=True) == 1.0
    assert alfa_b(15.0, -10.0, m_minimo=21.0) == 1.0
    # caso d) com só M_B abaixo do mínimo: padrão (D-227, leitura do TQS, só M_A conta) dá a fórmula,
    # 0,6 + 0,4·(−10/25) = 0,44; a opção conservadora (qualquer extremo) dá 1,0
    assert alfa_b(25.0, -10.0, m_minimo=21.0) == pytest.approx(0.44)
    assert alfa_b(25.0, -10.0, m_minimo=21.0, caso_d=CASO_D_MAIOR_EXTREMO) == pytest.approx(0.44)
    assert alfa_b(25.0, -10.0, m_minimo=21.0, caso_d=CASO_D_QUALQUER_EXTREMO) == 1.0
    # M_B abaixo e M_A acima do mínimo com a fórmula abaixo de 0,40: 0,6 + 0,4·(−30/50) = 0,36 → limite 0,40
    assert alfa_b(50.0, -30.0, m_minimo=40.0) == pytest.approx(0.40)
    # no limite exato (|M| = mínimo) o momento não é "menor que o mínimo"
    assert alfa_b(25.0, 21.0, m_minimo=21.0) == pytest.approx(0.6 + 0.4 * 21 / 25)


def test_lambda_1_limites():
    # αb = 1, e1/h = 0,8: 25 + 10 = 35
    assert lambda_1(0.8, 1.0) == pytest.approx(35.0)
    # αb = 0,4, e1/h = 0,5: (25 + 6,25)/0,4 = 78,125
    assert lambda_1(0.5, 0.4) == pytest.approx(78.125)
    assert lambda_1(0.0, 1.0) == pytest.approx(35.0)       # 25 → 35
    assert lambda_1(2.0, 0.4) == pytest.approx(90.0)       # 125 → 90


def test_gama_n1():
    assert gama_n1(120.0) == 1.0
    assert gama_n1(140.0) == 1.0
    assert gama_n1(175.0) == pytest.approx(1.25)            # 1 + 35/140


def test_pilar_20x50_por_extenso():
    """Pilar 20 × 50 cm, ℓe = 2,80 m nas duas direções, Nd = 1000 kN.

    Direção fraca (h = 0,20): I = 0,50·0,20³/12 = 3,3333e-4 m⁴, A = 0,10 m², i = √(3,3333e-3) = 0,057735 m,
    λ = 2,80/0,057735 = 48,497. M topo = 25, base = −10 (dupla curvatura), M1d,mín = 21: M_B = 10 < 21.
    Opção conservadora (caso d com qualquer extremo abaixo do mínimo): αb = 1, e1/h = (25/1000)/0,2 = 0,125,
    λ1 = 25 + 1,5625 = 26,5625 → 35; λ = 48,5 > 35: NÃO dispensa.
    Padrão (só M_A, D-227): αb = 0,6 − 0,4·0,4 = 0,44, λ1 = 26,5625/0,44 = 60,369 → dispensa.
    Direção forte (h = 0,50): I = 0,20·0,50³/12 = 2,0833e-3, i = 0,144338, λ = 19,399; momentos 10 e 5 abaixo do
    mínimo 30 → αb = 1; e1/h = (10/1000)/0,5 = 0,02; λ1 = 25,25 → 35; dispensa."""
    kw = dict(nd=1000.0, m_topo=25.0, m_base=-10.0, h=0.20, inercia=0.50 * 0.20 ** 3 / 12, area=0.10, le=2.80,
              fcd=FCD)
    fraca = analisar_direcao(**kw, caso_d=CASO_D_QUALQUER_EXTREMO)
    assert fraca.i == pytest.approx(0.057735, rel=1e-5)
    assert fraca.lam == pytest.approx(48.497, rel=1e-4)
    assert fraca.m1d_min == pytest.approx(21.0)
    assert fraca.alfa_b == 1.0
    assert fraca.e1_sobre_h == pytest.approx(0.125)
    assert fraca.lambda_1 == pytest.approx(35.0)
    assert not fraca.dispensa and not fraca.exige_fluencia and fraca.esbeltez_admissivel
    assert fraca.m1d_a == pytest.approx(25.0)
    lit = analisar_direcao(**kw)
    assert lit == analisar_direcao(**kw, caso_d=CASO_D_MAIOR_EXTREMO)
    assert lit.alfa_b == pytest.approx(0.44)
    assert lit.lambda_1 == pytest.approx(60.369, rel=1e-4)
    assert lit.dispensa
    forte = analisar_direcao(nd=1000.0, m_topo=10.0, m_base=5.0, h=0.50, inercia=0.20 * 0.50 ** 3 / 12,
                             area=0.10, le=2.80, fcd=FCD)
    assert forte.lam == pytest.approx(19.399, rel=1e-4)
    assert forte.alfa_b == 1.0
    assert forte.lambda_1 == pytest.approx(35.0)
    assert forte.m1d_a == pytest.approx(30.0)              # o mínimo governa o momento de cálculo
    assert forte.dispensa


def test_dispensa_estrita_no_limite():
    """λ = λ1 = 35 não dispensa (15.8.2: λ menor que λ1). 20 × 20, i = 0,2/√12, ℓe = 35·i; momentos nulos."""
    i = 0.2 / math.sqrt(12)
    r = analisar_direcao(nd=500.0, m_topo=0.0, m_base=0.0, h=0.2, inercia=0.2 ** 4 / 12, area=0.04,
                         le=35.0 * i, fcd=FCD)
    assert r.lam == pytest.approx(35.0)
    assert r.lambda_1 == pytest.approx(35.0)
    assert not r.dispensa
    r2 = analisar_direcao(nd=500.0, m_topo=0.0, m_base=0.0, h=0.2, inercia=0.2 ** 4 / 12, area=0.04,
                          le=34.9 * i, fcd=FCD)
    assert r2.dispensa


def test_balanco_e_tracao():
    """Balanço: ℓe = 2·3,0 = 6,0, αb = 1 mesmo com momentos de sinais opostos; tração é recusada."""
    le = comprimento_equivalente(2.6, 0.2, 3.0, balanco=True)
    r = analisar_direcao(nd=800.0, m_topo=40.0, m_base=-30.0, h=0.2, inercia=0.2 ** 4 / 12, area=0.04, le=le,
                         fcd=FCD, balanco=True)
    assert r.alfa_b == 1.0
    assert r.lam == pytest.approx(6.0 / (0.2 / math.sqrt(12)))
    with pytest.raises(ValueError):
        analisar_direcao(nd=-100.0, m_topo=0.0, m_base=0.0, h=0.2, inercia=0.2 ** 4 / 12, area=0.04, le=3.0,
                         fcd=FCD)


def test_pilar_esbelto_limites_da_emenda():
    """20 × 20, ℓe = 12 m: i = 0,20/√12 = 0,057735, λ = 207,85 > 200.
    Nd = 500 kN ≥ 0,10·fcd·Ac = 0,10·21 428,6·0,04 = 85,7 kN: não admissível. Nd = 80 kN: pouco comprimido, admitido.
    γn1 = 1 + (207,85 − 140)/140 = 1,4846; fluência e método geral obrigatórios."""
    for nd, ok in ((500.0, False), (80.0, True)):
        r = analisar_direcao(nd=nd, m_topo=20.0, m_base=20.0, h=0.20, inercia=0.2 ** 4 / 12, area=0.04,
                             le=12.0, fcd=FCD)
        assert r.lam == pytest.approx(12.0 / (0.2 / math.sqrt(12)))
        assert r.esbeltez_admissivel is ok
        assert r.lam == pytest.approx(207.85, rel=1e-4)
        assert r.gama_n1 == pytest.approx(1.4846, rel=1e-4)
        assert r.exige_fluencia and r.exige_metodo_geral and not r.dispensa


def test_alfa_b_altera_mb_opcional():
    """Critério opcional de paridade "M1d,mín altera MB" (D-227, D1-3b), à mão: o mínimo entra no M_B no sentido
    do M_A antes de 0,6 + 0,4·M_B'/M_A (15.8.2), com os limites 0,40 e 1,0."""
    # sinais opostos: M_B' = −10 + 21 = 11 → 0,6 + 0,4·11/25 = 0,776
    assert alfa_b(25.0, -10.0, m_minimo=21.0, altera_mb_tqs=True) == pytest.approx(0.776)
    # sinais opostos com |M_B| acima do mínimo também soma: −30 + 40 = 10 → 0,6 + 0,4·10/50 = 0,68
    assert alfa_b(50.0, -30.0, m_minimo=40.0, altera_mb_tqs=True) == pytest.approx(0.68)
    # mesmo sinal com |M_B| < mínimo: M_B' = 21 → 0,6 + 0,4·21/25 = 0,936
    assert alfa_b(25.0, 5.0, m_minimo=21.0, altera_mb_tqs=True) == pytest.approx(0.936)
    # mesmo sinal com |M_B| ≥ mínimo: não muda (0,6 + 0,4·22/25 = 0,952)
    assert alfa_b(25.0, 22.0, m_minimo=21.0, altera_mb_tqs=True) == pytest.approx(0.952)
    # M_A negativo: o sentido é o de M_A (10 − 21 = −11; −11/−25 = 0,44 → 0,776)
    assert alfa_b(-25.0, 10.0, m_minimo=21.0, altera_mb_tqs=True) == pytest.approx(0.776)
    # padrão: não altera
    assert alfa_b(25.0, -10.0, m_minimo=21.0) == pytest.approx(0.44)
    # M_A abaixo do mínimo continua αb = 1 (caso d)
    assert alfa_b(15.0, -10.0, m_minimo=21.0, altera_mb_tqs=True) == 1.0
    # M_B = 0: M_B' = 21 → 0,936
    assert alfa_b(25.0, 0.0, m_minimo=21.0, altera_mb_tqs=True) == pytest.approx(0.936)
    # com a opção conservadora do caso d), |M_B| < mínimo dá 1 antes do ajuste
    assert alfa_b(25.0, -10.0, m_minimo=21.0, altera_mb_tqs=True, caso_d=CASO_D_QUALQUER_EXTREMO) == 1.0
    # repasse por analisar_direcao: Nd = 1000, h = 0,20 → mínimo 1000·(0,015 + 0,03·0,2) = 21; αb = 0,776
    r = analisar_direcao(nd=1000.0, m_topo=25.0, m_base=-10.0, h=0.20, inercia=0.50 * 0.20 ** 3 / 12, area=0.10,
                         le=2.80, fcd=FCD, altera_mb_tqs=True)
    assert r.alfa_b == pytest.approx(0.776)
