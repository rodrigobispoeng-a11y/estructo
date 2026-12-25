"""Linhas que se veem de um conjunto de sólidos, com contas à mão."""

from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.geometria import linhas_ocultas as lo
from estructo.geometria import vista_de_solidos as vs

X, Y, Z = np.eye(3)


def _prisma(contorno, z0: float, z1: float, tipo: str = "") -> vs.Corpo:
    n = len(contorno)
    a, b = [(x, y, z0) for x, y in contorno], [(x, y, z1) for x, y in contorno]
    return vs.corpo([np.array(f, float) for f in (a[::-1], b, *([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]] for k in range(n)))], tipo)


def _caixa(x0, y0, z0, x1, y1, z1, tipo="") -> vs.Corpo:
    return _prisma([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, tipo)


def _comprimento(linhas) -> float:
    return sum(math.dist(a.a, a.b) for a in linhas)


def test_reta_atras_de_um_quadrado_perde_o_trecho_coberto():
    tris = lo.triangulos([np.array([(0, 0, 10), (100, 0, 10), (100, 100, 10), (0, 100, 10)], float)])
    segs = np.array([[(-50, 50, 0), (150, 50, 0)], [(-50, 50, 20), (150, 50, 20)], [(-50, 50, 0), (150, 50, 20)]], float)
    s, u, v = lo.visiveis(segs, tris)
    # uma linha escondida exatamente sobre a diagonal que divide o quadrado em dois triângulos também some
    assert not len(lo.visiveis(np.array([[(10, 10, 0), (90, 90, 0)]], float), tris)[0])
    de = {k: [(round(a, 3), round(b, 3)) for i, a, b in zip(s, u, v) if i == k] for k in range(3)}
    # atrás: de x = 0 a 100, em 200 de comprimento; à frente: nada; a que atravessa sai do quadrado em z = 10 − 0,5, em x = −50 + 200 · 0,475 = 45
    assert de == {0: [(0.0, 0.25), (0.75, 1.0)], 1: [(0.0, 1.0)], 2: [(0.0, 0.25), (0.475, 1.0)]}


def test_cubo_de_frente_e_cubo_atras_de_outro():
    frente = _caixa(0, 0, 100, 100, 100, 200)
    assert _comprimento(vs.perspectiva([frente], X, Y)) == pytest.approx(400.0)
    # o de trás, 100 × 100, aparece 50 à direita e 50 acima: do contorno de 400 o da frente cobre o canto de 50 + 50
    atras = _caixa(50, 50, 0, 150, 150, 50)
    assert _comprimento(vs.perspectiva([frente, atras], X, Y)) == pytest.approx(400.0 + 300.0, abs=0.01)


def test_cubo_em_isometrica_mostra_nove_arestas():
    d = np.array([1.0, -1.0, 0.0]) / math.sqrt(2)
    para = np.ones(3) / math.sqrt(3)
    ls = vs.perspectiva([_caixa(0, 0, 0, 100, 100, 100)], d, np.cross(para, d))
    assert _comprimento(ls) == pytest.approx(9 * 100 * math.sqrt(2 / 3), rel=1e-4)


def test_face_concava_nao_cobre_a_reentrancia():
    # L de 100 × 100 com abas de 30 por cima de uma caixa pequena na reentrância e de outra atrás da aba
    ele = _prisma([(0, 0), (100, 0), (100, 30), (30, 30), (30, 100), (0, 100)], 50, 60)
    livre, coberta = _caixa(50, 50, 0, 70, 70, 10), _caixa(50, 5, 0, 70, 25, 10)
    ls = vs.perspectiva([ele, livre, coberta], X, Y)
    assert _comprimento([a for a in ls if a.corpo is livre]) == pytest.approx(80.0)
    assert not [a for a in ls if a.corpo is coberta]


def test_linhas_iguais_de_corpos_encostados_saem_uma_vez():
    a, b = _caixa(0, 0, 0, 100, 100, 100), _caixa(100, 0, 0, 200, 100, 100)
    assert _comprimento(vs.perspectiva([a, b], X, Y)) == pytest.approx(2 * 200 + 3 * 100)


def test_muitos_corpos_dao_o_mesmo_que_o_calculo_por_amostras():
    """Com mais de 2.000 triângulos o cálculo vai por etapas; o oráculo é a conta direta, ponto a ponto, de quem está na frente."""
    g = np.random.default_rng(7)
    caixas = [np.r_[a, a + b] for a, b in zip(g.uniform(0, 900, (260, 3)), g.uniform(5, 200, (260, 3)))]
    corpos = [_caixa(*c) for c in caixas]
    segs = np.concatenate([c.arestas for c in corpos])
    s, u, v = lo.visiveis(segs, lo.triangulos([f for c in corpos for f in c.faces]))
    C = np.array(caixas)
    for k in g.choice(len(segs), 400, replace=False):
        f = float(g.uniform(0, 1))
        p = segs[k, 0] + f * (segs[k, 1] - segs[k, 0])
        dentro = np.minimum(p[:2] - C[:, :2], C[:, 3:5] - p[:2]).min(1)
        if np.any(np.abs(dentro) < 0.01) and np.any((np.abs(dentro) < 0.01) & (C[:, 5] > p[2] + 1)):
            continue                                                       # em cima da borda de quem está na frente
        coberto = bool(np.any((dentro > 0) & (C[:, 5] > p[2] + 0.5)))
        visto = bool(np.any((s == k) & (u <= f) & (f <= v)))
        assert visto != coberto, (k, f)


def test_furos_saem_so_do_lado_que_se_ve():
    c = _caixa(0, 0, 0, 100, 100, 10)
    anel = lambda z: np.array([[(40, 40, z), (60, 40, z)], [(60, 40, z), (50, 60, z)], [(50, 60, z), (40, 40, z)]], float)          # noqa: E731
    lado = math.hypot(10, 20)
    assert _comprimento(vs.perspectiva([c], X, Y, 0.0, [(c, anel(10.0)), (c, anel(0.0))])) == pytest.approx(400 + 20 + 2 * lado)


@pytest.mark.parametrize("lados", [10, 24, 48])
def test_tubo_redondo_mostra_os_dois_lados_do_contorno(lados):
    """Tubo ø100 × 3000 deitado em x, visto de cima: os lados do contorno ficam a ±50 cos(meio passo) no máximo do eixo e têm 3000."""
    roda = [(50 * math.cos(2 * math.pi * k / lados), 50 * math.sin(2 * math.pi * k / lados)) for k in range(lados)]
    tubo = vs.prisma(roda, 0.0, 3000.0, np.column_stack([Y, Z, X]), np.zeros(3))
    longas = [a for a in vs.perspectiva([tubo], X, Y) if math.dist(a.a, a.b) > 2999]
    ys = sorted(a.a[1] for a in longas)
    assert ys[0] == pytest.approx(-50.0, abs=0.01) and ys[-1] == pytest.approx(50.0, abs=0.01)
    if lados > 18:                                   # com menos, as arestas são vivas e aparecem todas
        assert len(longas) == 2


def test_boca_do_tubo_quadrado_deixa_ver_dentro():
    """Tubo 100 × 100 × 5 em pé, visto pela boca, com um cubo de 20 no fundo dele: os quadrados de 400 e 360 e os 80 do cubo."""
    quadrado = lambda a, z: np.array([(-a, -a, z), (a, -a, z), (a, a, z), (-a, a, z)], float)                # noqa: E731
    faces, vazios = [quadrado(50, 0), quadrado(50, 200)], {0: [quadrado(45, 0)], 1: [quadrado(45, 200)]}
    for a in (50, 45):
        b, c = quadrado(a, 0), quadrado(a, 200)
        faces += [np.array([b[k], b[(k + 1) % 4], c[(k + 1) % 4], c[k]]) for k in range(4)]
    tubo, cubo = vs.corpo(faces, vazios=vazios), _caixa(-10, -10, 20, 10, 10, 40)
    assert _comprimento(vs.perspectiva([tubo, cubo], X, Y)) == pytest.approx(400 + 360 + 80, abs=0.05)


def test_recorte_pequeno_numa_face_de_12_m_nao_tapa_o_que_passa_atras():
    f = np.array([(0, 0, 0), (12000, 0, 0), (12000, 300, 0), (6012, 300, 0), (6012, 290, 0), (6000, 290, 0), (6000, 300, 0), (0, 300, 0)], float)
    s, u, v = lo.visiveis(np.array([[(6002, 295, -50), (6010, 295, -50)]], float), lo.triangulos([f]))
    assert (list(s), list(u), list(v)) == ([0], [0.0], [1.0])
