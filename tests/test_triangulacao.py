"""I.3: triangulação com furos para a malha 3D (Eberly, "Triangulation by Ear Clipping").

Oráculos calculados à mão:
- V vértices e H furos → V + 2H − 2 triângulos (polígono sem vértices colineares).
- Soma das áreas dos triângulos = área do contorno − áreas dos furos.
- Quadrado 4 × 4 com furo 1 × 1: 16 − 1 = 15 m²; 8 vértices, 1 furo → 8 triângulos.
- "L" 0..4 × 0..4 sem o quadrante 2..4 × 2..4: 16 − 4 = 12 m², 6 vértices → 4 triângulos.
- Laje 6 × 5 com dois furos 1 × 1 e 0,5 × 2: 30 − 1 − 1 = 28 m²; 12 vértices, 2 furos → 14 triângulos.
"""
import pytest

from estructo.geometria.triangulacao import triangular


def _area(pts, tri):
    soma = 0.0
    for a, b, c in tri:
        (x1, y1), (x2, y2), (x3, y3) = pts[a], pts[b], pts[c]
        s = ((x2 - x1) * (y3 - y1) - (y2 - y1) * (x3 - x1)) / 2
        assert s > 0                     # todos anti-horários, nenhum degenerado
        soma += s
    return soma


def test_quadrado_e_l():
    pts, tri = triangular([(0, 0), (4, 0), (4, 4), (0, 4)])
    assert len(tri) == 2 and _area(pts, tri) == pytest.approx(16)
    pts, tri = triangular([(0, 0), (4, 0), (4, 2), (2, 2), (2, 4), (0, 4)])
    assert len(tri) == 4 and _area(pts, tri) == pytest.approx(12)


def test_sentido_horario_vira_anti_horario():
    pts, tri = triangular([(0, 4), (4, 4), (4, 0), (0, 0)])
    assert len(tri) == 2 and _area(pts, tri) == pytest.approx(16)


def test_quadrado_com_furo():
    pts, tri = triangular([(0, 0), (4, 0), (4, 4), (0, 4)], [[(1, 1), (2, 1), (2, 2), (1, 2)]])
    assert len(pts) == 8 and len(tri) == 8 and _area(pts, tri) == pytest.approx(15)


def test_laje_com_dois_furos():
    contorno = [(0, 0), (6, 0), (6, 5), (0, 5)]
    furos = [[(1, 1), (2, 1), (2, 2), (1, 2)], [(4, 1), (4.5, 1), (4.5, 3), (4, 3)]]
    pts, tri = triangular(contorno, furos)
    assert len(tri) == 12 + 2 * 2 - 2 and _area(pts, tri) == pytest.approx(28)
    assert {i for t in tri for i in t} == set(range(12))      # todos os vértices usados


def test_contorno_degenerado_falha():
    with pytest.raises(ValueError):
        triangular([(0, 0), (1, 1)])


# --- cobertura: cada ponto da laje (fora dos furos) cai em exatamente um triângulo --------------------
def _dentro(p, a, b, c):
    def cr(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    return cr(a, b, p) > 1e-12 and cr(b, c, p) > 1e-12 and cr(c, a, p) > 1e-12


def _no_poligono(p, anel):
    dentro = False
    for k in range(len(anel)):
        (x1, y1), (x2, y2) = anel[k - 1], anel[k]
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1):
            dentro = not dentro
    return dentro


def _confere_cobertura(contorno, furos, n=600, semente=7):
    import random
    rng = random.Random(semente)
    pts, tri = triangular(contorno, furos)
    xs = [p[0] for p in contorno]
    ys = [p[1] for p in contorno]
    area_esperada = abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(contorno, contorno[1:] + contorno[:1]))) / 2
    for f in furos:
        area_esperada -= abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(f, f[1:] + f[:1]))) / 2
    assert _area(pts, tri) == pytest.approx(area_esperada)
    for _ in range(n):
        p = (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)))
        na_laje = _no_poligono(p, contorno) and not any(_no_poligono(p, f) for f in furos)
        quantos = sum(_dentro(p, pts[a], pts[b], pts[c]) for a, b, c in tri)
        assert quantos == (1 if na_laje else 0), p


def test_pontes_concorrentes_de_tres_furos():
    # caso da revisão da I.3a: a ponte do 3º furo cruzava a do 2º
    contorno = [(0, 0), (10, 0), (10, 10), (0, 10)]
    furos = [[(0.5, 7.5), (0.8, 7.5), (0.8, 8.5), (0.5, 8.5)], [(3, 6.5), (3.5, 6.5), (3.5, 6.8), (3, 6.8)],
             [(2, 8), (2.3, 8), (2.3, 9), (2, 9)]]
    _confere_cobertura(contorno, furos)


def test_contorno_concavo_com_furo_e_furos_alinhados():
    l = [(0, 0), (8, 0), (8, 3), (3, 3), (3, 8), (0, 8)]
    _confere_cobertura(l, [[(1, 1), (2, 1), (2, 2), (1, 2)], [(1, 5), (2, 5), (2, 6), (1, 6)],
                           [(5, 1), (6, 1), (6, 2), (5, 2)]])
    _confere_cobertura([(0, 0), (9, 0), (9, 3), (0, 3)],
                       [[(1, 1), (2, 1), (2, 2), (1, 2)], [(4, 1), (5, 1), (5, 2), (4, 2)],
                        [(7, 1), (8, 1), (8, 2), (7, 2)]])


def test_vertices_colineares_e_anel_fechado():
    _confere_cobertura([(0, 0), (2, 0), (4, 0), (4, 4), (0, 4), (0, 2)], [[(1, 1), (3, 1), (3, 3), (1, 3)]])
    pts, tri = triangular([(0, 0), (4, 0), (4, 4), (0, 4), (0, 0)])
    assert len(pts) == 4 and len(tri) == 2


def test_lajes_aleatorias_com_ate_oito_furos():
    import random
    rng = random.Random(20261109)
    for caso in range(120):
        w, h = rng.uniform(3, 12), rng.uniform(3, 12)
        furos = []
        for _ in range(rng.randint(1, 8)):          # furos em células de uma grade 4 × 4, sem se tocar
            i, j = rng.randrange(4), rng.randrange(4)
            if any(f[0] == (i, j) for f in furos):
                continue
            x0 = w * (i + rng.uniform(0.1, 0.4)) / 4
            y0 = h * (j + rng.uniform(0.1, 0.4)) / 4
            x1 = w * (i + rng.uniform(0.6, 0.9)) / 4
            y1 = h * (j + rng.uniform(0.6, 0.9)) / 4
            furos.append(((i, j), [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))
        _confere_cobertura([(0, 0), (w, 0), (w, h), (0, h)], [f for _, f in furos], n=150, semente=caso)
