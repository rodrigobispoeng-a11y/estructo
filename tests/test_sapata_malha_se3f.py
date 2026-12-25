"""SE.3f: a sapata em malha sobre as molas do solo. Oráculos: base rígida (N/A ± M/W), viga finita em base elástica (Hetényi, 1946, item de viga de
comprimento finito com carga no centro) e equilíbrio."""
import math

import numpy as np
import pytest

from estructo.fundacoes.interacao import sapata_malha as sma

E, KV = 26.0e6, 30.0e3                    # kPa e kN/m³


def quadrado(x, y, b=0.20):
    return [(x - b / 2, y - b / 2), (x + b / 2, y - b / 2), (x + b / 2, y + b / 2), (x - b / 2, y + b / 2)]


def retangulo(lx, ly):
    return [(0.0, 0.0), (lx, 0.0), (lx, ly), (0.0, ly)]


def resolver(m, forcas):
    """n × 6 dos nós com `forcas` (kN e kN·m) nos nós dos pilares."""
    return m.deslocamentos(np.linalg.solve(m.k, np.asarray(forcas, dtype=float).ravel()))


def test_rigida_com_momento():
    """2,4 × 1,6 × 0,6 m, N = 600 kN e M = 120 kN·m em torno de y: σ = N/A ± M/W nas bordas; o recalque é N/(A·CRV). As molas concentradas nos nós dão à
    base a inércia do trapézio, 1 + 2/n² maior que a da área."""
    lx, ly = 2.4, 1.6
    m = sma.malha(retangulo(lx, ly), 0.60, E, [(1.2, 0.8, 0.0)], [quadrado(1.2, 0.8)], -0.60, KV, rigida=True)
    u = resolver(m, [(0.0, 0.0, -600.0, 0.0, 120.0, 0.0)])
    s, n = m.tensoes(u), m.divisoes[0]
    flexao = 6.0 * 120.0 / (ly * lx ** 2) / (1.0 + 2.0 / n ** 2)
    medio = 600.0 / (lx * ly)
    assert (s.max(), s.min()) == pytest.approx((medio + flexao, medio - flexao), rel=2e-3)
    assert -u[0, 2] == pytest.approx(medio / KV, rel=2e-3)
    assert float(s @ m.areas) == pytest.approx(600.0, rel=1e-6)
    assert float((s * m.areas) @ (m.locais[:, 0] - lx / 2)) == pytest.approx(120.0, rel=1e-3)


def test_horizontal_da_translacao_e_giro():
    """H no nó da base, 0,6 m acima do fundo: desloca H/(A·CRH) e gira H·h/(CRV·I)."""
    lx, ly, h, crh = 2.4, 1.6, 0.60, 0.5 * KV
    m = sma.malha(retangulo(lx, ly), h, E, [(1.2, 0.8, 0.0)], [quadrado(1.2, 0.8)], -h, KV, crh, rigida=True)
    u = resolver(m, [(50.0, 0.0, 0.0, 0.0, 0.0, 0.0)])
    giro = 50.0 * h / (KV * ly * lx ** 3 / 12.0 * (1.0 + 2.0 / m.divisoes[0] ** 2))
    assert u[0, 4] == pytest.approx(giro, rel=3e-3)
    assert u[0, 0] == pytest.approx(50.0 / (lx * ly * crh) + giro * h, rel=3e-3)


def test_dois_pilares_na_rigida():
    """Associada 4,0 × 1,6: 500 e 300 kN a ±1,2 m: a resultante sai do centro e a base inclina como um corpo só."""
    nos = [(0.8, 0.8, 0.0), (3.2, 0.8, 0.0)]
    m = sma.malha(retangulo(4.0, 1.6), 0.60, E, nos, [quadrado(x, y) for x, y, _z in nos], -0.60, KV, rigida=True)
    u = resolver(m, [(0, 0, -500.0, 0, 0, 0), (0, 0, -300.0, 0, 0, 0)])
    s, momento = m.tensoes(u), 200.0 * 1.2
    flexao = 6.0 * momento / (1.6 * 4.0 ** 2) / (1.0 + 2.0 / m.divisoes[0] ** 2)
    assert (s.max(), s.min()) == pytest.approx((125.0 + flexao, 125.0 - flexao), rel=3e-3)
    assert m.k.shape == (12, 12) and np.allclose(m.k, m.k.T) and np.abs(m.k[:6, 6:]).max() > 0.0


def hetenyi(p, b, h, comprimento, k):
    """(flecha no centro, na ponta) da viga finita com P no centro."""
    ei = E * b * h ** 3 / 12.0
    lam = (k * b / (4.0 * ei)) ** 0.25
    x = lam * comprimento
    base = p * lam / (2.0 * k * b) / (math.sinh(x) + math.sin(x))
    return base * (math.cosh(x) + math.cos(x) + 2.0), 4.0 * base * math.cosh(x / 2.0) * math.cos(x / 2.0)


def test_flexivel_e_a_viga_em_base_elastica():
    """Faixa de 6,0 × 0,5 × 0,25 m com o pilar no meio: como viga de Hetényi, com a largura toda presa ao pilar, a flecha no centro e a ponta que sobe."""
    crv = 2.0 * KV
    m = sma.malha(retangulo(6.0, 0.5), 0.25, E, [(3.0, 0.25, -0.25)], [[(2.99, 0.0), (3.01, 0.0), (3.01, 0.5), (2.99, 0.5)]], -0.25, crv, numero=(60, 4))
    u = resolver(m, [(0.0, 0.0, -100.0, 0.0, 0.0, 0.0)])
    centro, ponta = hetenyi(100.0, 0.5, 0.25, 6.0, crv)
    assert -u[0, 2] == pytest.approx(centro, rel=5e-3)
    na_ponta = [-u[1 + i, 2] for i, (x, _y) in enumerate(m.locais) if x == 0.0]
    assert np.mean(na_ponta) == pytest.approx(ponta, abs=0.01 * centro) and ponta < 0.0
    assert m.tensoes(u).min() < 0.0                           # a mola também traciona, como na referência
    assert float(m.tensoes(u) @ m.areas) == pytest.approx(100.0, rel=1e-6)


def test_flexivel_concentra_a_tensao_no_pilar():
    """Mesma carga: baixa e flexível passa mais ao solo sob o pilar; a rígida é uniforme. A altura grande leva a flexível à rígida."""
    def maior(h, rigida):
        m = sma.malha(retangulo(3.0, 3.0), h, E, [(1.5, 1.5, 0.0)], [quadrado(1.5, 1.5, 0.3)], -h, KV, rigida=rigida)
        return m.tensoes(resolver(m, [(0, 0, -900.0, 0, 0, 0)])).max()
    assert maior(0.6, True) == pytest.approx(100.0, rel=2e-3)
    assert maior(0.25, False) > 1.2 * 100.0
    assert maior(3.0, False) == pytest.approx(100.0, rel=0.01)


def test_peso_da_sapata_solta():
    """Reta: recalque uniforme W/(A·CRV), mais o do reaterro. Chanfrada: a soma das reações é o peso, e o volume sai da altura em cada faixa."""
    m = sma.malha(retangulo(2.4, 1.6), 0.60, E, [(1.2, 0.8, 0.0)], [quadrado(1.2, 0.8)], -0.60, KV)
    assert float(m.volumes.sum()) == pytest.approx(2.4 * 1.6 * 0.6)
    u = m.do_peso(57.6, 100.0)
    assert -u[:, 2] == pytest.approx(np.full(len(u), 157.6 / (2.4 * 1.6 * KV)), rel=1e-6)
    assert np.abs(u[:, 3:]).max() < 1e-9
    m = sma.malha(retangulo(2.4, 1.6), lambda x, _y: 0.30 + 0.30 * min(x, 2.4 - x) / 1.2, E, [(1.2, 0.8, 0.0)], [quadrado(1.2, 0.8)], -0.60, KV)
    assert float(m.volumes.sum()) == pytest.approx(2.4 * 1.6 * 0.45, rel=1e-2)
    assert float(m.tensoes(m.do_peso(40.0)) @ m.areas) == pytest.approx(40.0, rel=1e-6)
    assert {b.altura for b in m.barras if not b.rigida} != {0.60}


def test_molas_somam_a_area_e_metade_no_bordo():
    m = sma.malha(retangulo(2.4, 1.6), 0.60, E, [(1.2, 0.8, 0.0)], [quadrado(1.2, 0.8)], -0.60, KV, 0.5 * KV, numero=(4, 4))
    k = m.molas()
    assert k.sum(axis=0) == pytest.approx(np.array([0.5, 0.5, 1.0]) * KV * 2.4 * 1.6)
    assert k[0, 2] == pytest.approx(KV * 0.3 * 0.2) and k[1, 2] == pytest.approx(2 * k[0, 2]) and k[6, 2] == pytest.approx(4 * k[0, 2])


def test_girada_no_edificio_da_o_mesmo():
    """A sapata girada de 30° com o momento girado junto: as mesmas tensões, na mesma ordem de nós."""
    c, s = math.cos(math.radians(30.0)), math.sin(math.radians(30.0))

    def g(q):
        return 5.0 + c * q[0] - s * q[1], -2.0 + s * q[0] + c * q[1]
    base = retangulo(2.4, 1.6)
    saida = []
    for f, mom in ((lambda q: q, (0.0, 90.0)), (g, (-s * 90.0, c * 90.0))):
        m = sma.malha([f(q) for q in base], 0.45, E, [(*f((1.0, 0.8)), 0.0)], [[f(q) for q in quadrado(1.0, 0.8)]], -0.45, KV)
        saida.append(m.tensoes(resolver(m, [(0.0, 0.0, -500.0, *mom, 0.0)])))
    assert saida[1] == pytest.approx(saida[0], rel=1e-5)            # as coordenadas são arredondadas a 1e-6 m


@pytest.mark.parametrize("troca, texto", [({"contorno": [(0, 0), (2, 0), (1.5, 1), (0, 1)]}, "retangular"), ({"crv": 0.0}, "nulos"),
                                          ({"nos": [(9.0, 9.0, 0.0)], "secoes": [quadrado(9.0, 9.0)]}, "fora da sapata")])
def test_recusa(troca, texto):
    dados = {"contorno": retangulo(2.4, 1.6), "alturas": 0.6, "e": E, "nos": [(1.2, 0.8, 0.0)], "secoes": [quadrado(1.2, 0.8)], "z": -0.6, "crv": KV, **troca}
    with pytest.raises(ValueError, match=texto):
        sma.malha(**dados)
