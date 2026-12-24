"""Recalques da fundação, bacia e distorção angular (D-725). Oráculos calculados à mão no próprio teste; os motores de
recalque (SapataCalc e FundaCalc) têm os testes deles (`test_recalque_estacas_fundacalc.py` e os do SapataCalc)."""
import math

import pytest

from estructo.fundacoes import recalques as rq


def _p(pid, x, y, w, el="E", tipo="sapata"):
    return rq.RecalquePilar(pid, pid, x, y, 0.0, w, el + pid if el == "E" else el, el, tipo)


def test_plano_do_bloco_rigido():
    """Quatro estacas com w = 10 + 2x + 3y (mm): o plano volta exato e o pilar em (0,5; 0,5) recalca 12,5 mm."""
    est = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    a, b, c = rq.plano_rigido([(x, y, 10 + 2 * x + 3 * y) for x, y in est])
    assert (a, b, c) == pytest.approx((10, 2, 3))
    assert a + b * 0.5 + c * 0.5 == pytest.approx(12.5)
    # duas estacas a ±1,5 m com 4 e 8 mm: linear entre elas, o pilar em x = 0,75 → 4 + (0,75 + 1,5)/3·4 = 7 mm
    a, b, c = rq.plano_rigido([(-1.5, 0.0, 4.0), (1.5, 0.0, 8.0)])
    assert a + b * 0.75 == pytest.approx(7.0) and c == pytest.approx(0.0)


def test_distorcao_entre_vizinhos_e_no_mesmo_bloco():
    """P1 (0, 0) 10 mm, P2 (6, 0) 22 mm: β = 12/6000 = 1/500, no limite (atende); P3 (0, 5) 10 mm: β = 0 com P1;
    P2–P3: |22 − 10| / √61 = 12/7810,2 = 1/650,9."""
    ps = [_p("P1", 0, 0, 0.010), _p("P2", 6, 0, 0.022), _p("P3", 0, 5, 0.010)]
    ds = {(d.a, d.b): d for d in rq.distorcoes(ps)}
    assert set(ds) == {("P1", "P2"), ("P1", "P3"), ("P2", "P3")}
    assert ds["P1", "P2"].beta == pytest.approx(1 / 500) and ds["P1", "P2"].ok
    assert ds["P1", "P3"].um_sobre is None
    assert ds["P2", "P3"].um_sobre == pytest.approx(math.sqrt(61) / 0.012)
    # β acima do limite: 13 mm em 6 m = 1/461,5 não atende
    assert not rq.Distorcao("a", "b", 6.0, 0.013, False).ok


def test_pares_de_delaunay_e_do_mesmo_elemento():
    """Quadrado 4 × 4: Delaunay dá os 4 lados e uma diagonal (5 pares). A e C (diagonal) no mesmo bloco: o par entra
    sempre, seja qual for a diagonal que a triangulação escolher."""
    quad = [(0, 0), (4, 0), (4, 4), (0, 4)]
    assert len(rq.pares_vizinhos(quad)) == 5
    ps = [_p("A", 0, 0, 0.01, "B1"), _p("B", 4, 0, 0.01, "S1"), _p("C", 4, 4, 0.012, "B1"), _p("D", 0, 4, 0.01, "S2")]
    ds = {(d.a, d.b): d for d in rq.distorcoes(ps)}
    assert ("A", "C") in ds and ds["A", "C"].mesmo_elemento
    assert ds["A", "C"].distancia == pytest.approx(4 * math.sqrt(2))
    # alinhados (sem triângulo): os vizinhos em sequência ao longo da linha
    assert rq.pares_vizinhos([(0, 0), (10, 0), (5, 0)]) == {(0, 2), (1, 2)}


def test_limite_da_distorcao_pelo_criterio():
    """O limite vem do critério `fundacoes_distorcao_limite` (n de 1/n, padrão 500): 12 mm em 4,5 m = 1/375 passa de
    1/500 e atende 1/300."""
    d = rq.Distorcao("a", "b", 4.5, 0.012, False)
    assert not d.ok and rq.Distorcao("a", "b", 4.5, 0.012, False, 1 / 300).ok
    from estructo.criterios import valor_efetivo
    assert float(valor_efetivo("fundacoes_distorcao_limite", (), "NBR 6118:2023").valor) == 500.0


def test_reacao_da_viga_alavanca():
    """Bastos (2019), 1.10: R1 = N1·ℓ/(ℓ − e). N1 = 500 kN, ℓ = 5 m, e = 0,5 m: R1 = 2500/4,5 = 555,56 kN,
    ΔN = 55,56 kN."""
    assert rq.reacao_alavanca(500.0, 5.0, 0.5) == pytest.approx(2500 / 4.5 - 500)
    with pytest.raises(ValueError):
        rq.reacao_alavanca(500.0, 1.0, 1.0)


def test_campo_do_terreno_de_uma_sapata():
    """Uma área 2 × 2 m com 100 kPa sobre uma camada de 4 m (E = 10 MPa, ν = 0,3), apoio na superfície: no centro,
    Steinbrenner com quatro cantos 1 × 1 (Bowles, 5-16a): w = 4·q·B′(1 − ν²)/E·(F1 + (1 − 2ν)/(1 − ν)·F2), B′ = 1,
    m = 1, n = H/B′ = 4. F1 e F2 calculados abaixo pelas expressões de Steinbrenner; longe (30 m), ~0."""
    from estructo.fundacoes.sapatas.sapatacalc import settlement as st
    m, n = 1.0, 4.0
    a0 = m * math.log((1 + math.sqrt(m * m + 1)) * math.sqrt(m * m + n * n) / (m * (1 + math.sqrt(m * m + n * n + 1))))
    a1 = math.log((m + math.sqrt(m * m + 1)) * math.sqrt(1 + n * n) / (m + math.sqrt(m * m + n * n + 1)))
    a2 = m / (n * math.sqrt(m * m + n * n + 1))
    f1 = (a0 + a1) / math.pi
    f2 = n / (2 * math.pi) * math.atan(a2)
    nu, E, q = 0.3, 10e3, 100.0
    esperado = 4 * q * 1.0 * (1 - nu ** 2) / E * (f1 + (1 - 2 * nu) / (1 - nu) * f2)
    camadas = [st.CamadaSolo(0.0, 4.0, 10.0, nu)]
    w = st.recalque_retangulo([(0.0, 0.0), (30.0, 0.0)], -1.0, 1.0, -1.0, 1.0, q, camadas, 0.0, 4.0)
    assert w[0] == pytest.approx(esperado, rel=1e-6) and w[1] < 1e-5 * w[0]
