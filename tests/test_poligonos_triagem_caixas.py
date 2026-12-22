"""I4/I8 (11/12/2026, desempenho): a triagem pelas caixas em `poligonos` não muda nenhuma resposta.

Oráculo independente: as funções como eram antes da triagem (copiadas abaixo, sem atalho nenhum, do commit 4257f7b),
comparadas com as novas em milhares de casos sorteados, inclusive os quase degenerados (pontos a poucos TOL, lados
colineares, vértices repetidos, coordenada NaN)."""
import math
import random

from estructo.geometria import poligonos as pg
from estructo.geometria.poligonos import TOL, TOL_AREA, area, distancia_ponto_segmento, ponto_no_poligono, DENTRO, FORA


def _lado(o, a, p):
    comp = math.hypot(a[0] - o[0], a[1] - o[1])
    if comp == 0.0:
        return 0
    dist = ((a[0] - o[0]) * (p[1] - o[1]) - (a[1] - o[1]) * (p[0] - o[0])) / comp
    if abs(dist) <= TOL:
        return 0
    return 1 if dist > 0 else -1


def _no_segmento(p, a, b):
    return (min(a[0], b[0]) - TOL <= p[0] <= max(a[0], b[0]) + TOL
            and min(a[1], b[1]) - TOL <= p[1] <= max(a[1], b[1]) + TOL)


def tocam_antigo(a, b, c, d):
    o1, o2 = _lado(a, b, c), _lado(a, b, d)
    o3, o4 = _lado(c, d, a), _lado(c, d, b)
    if o1 != o2 and o3 != o4 and 0 not in (o1, o2, o3, o4):
        return True
    return ((o1 == 0 and _no_segmento(c, a, b)) or (o2 == 0 and _no_segmento(d, a, b))
            or (o3 == 0 and _no_segmento(a, c, d)) or (o4 == 0 and _no_segmento(b, c, d))
            or min(distancia_ponto_segmento(c, a, b), distancia_ponto_segmento(d, a, b),
                   distancia_ponto_segmento(a, c, d), distancia_ponto_segmento(b, c, d)) <= TOL)


def _arestas(p):
    return [(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]


def problemas_antigo(poligono):
    if len(poligono) < 3:
        return ["contorno precisa de pelo menos 3 vértices"]
    if not all(math.isfinite(c) for p in poligono for c in p):
        return ["coordenada inválida"]
    for i, p in enumerate(poligono):
        for q in poligono[i + 1:]:
            if math.hypot(p[0] - q[0], p[1] - q[1]) <= TOL:
                return ["vértice repetido"]
    arestas = _arestas(poligono)
    n = len(arestas)
    for i in range(n):
        for j in range(i + 1, n):
            vizinhos = j == i + 1 or (i == 0 and j == n - 1)
            a, b = arestas[i]
            c, d = arestas[j]
            if vizinhos:
                comum, outro_i, outro_j = (b, a, d) if j == i + 1 else (a, b, c)
                if (distancia_ponto_segmento(outro_j, outro_i, comum) <= TOL
                        or distancia_ponto_segmento(outro_i, comum, outro_j) <= TOL):
                    return ["lados vizinhos sobrepostos"]
            elif tocam_antigo(a, b, c, d):
                return ["lados se cruzam ou se encostam"]
    if area(poligono) <= TOL_AREA:
        return ["área nula"]
    return []


def contido_antigo(interno, externo):
    if any(ponto_no_poligono(p, externo) != DENTRO for p in interno):
        return False
    return not any(tocam_antigo(a, b, c, d) for a, b in _arestas(interno) for c, d in _arestas(externo))


def sobrepoem_antigo(p1, p2):
    x1, y1 = [q[0] for q in p1], [q[1] for q in p1]
    x2, y2 = [q[0] for q in p2], [q[1] for q in p2]
    if min(x1) > max(x2) + TOL or min(x2) > max(x1) + TOL or min(y1) > max(y2) + TOL or min(y2) > max(y1) + TOL:
        return False
    if any(tocam_antigo(a, b, c, d) for a, b in _arestas(p1) for c, d in _arestas(p2)):
        return True
    return (ponto_no_poligono(p1[0], p2) != FORA) or (ponto_no_poligono(p2[0], p1) != FORA)


def _coord(r, grade):
    escolha = r.random()
    if escolha < 0.5:                       # em grade: colineares, encostados, repetidos
        return r.randint(0, grade) * 0.5
    if escolha < 0.8:                       # na grade a poucos TOL
        return r.randint(0, grade) * 0.5 + r.choice((-3, -2, -1.5, -1, -0.5, 0.5, 1, 1.5, 2, 3)) * TOL
    return r.uniform(0, grade * 0.5)


def _poligono(r, n, grade=6):
    return [(_coord(r, grade), _coord(r, grade)) for _ in range(n)]


def test_segmentos_se_tocam_igual_ao_antigo():
    r = random.Random(11122026)
    for _ in range(60000):
        a, b, c, d = _poligono(r, 4, grade=r.choice((2, 4, 20)))
        assert pg.segmentos_se_tocam(a, b, c, d) == tocam_antigo(a, b, c, d), (a, b, c, d)


def test_segmentos_com_coordenada_nao_finita_seguem_a_conta_completa():
    for ruim in (math.nan, math.inf, -math.inf):
        for k in range(8):
            pts = [[0.0, 0.0], [1.0, 0.0], [5.0, 5.0], [6.0, 5.0]]
            pts[k // 2][k % 2] = ruim
            a, b, c, d = map(tuple, pts)
            assert pg.segmentos_se_tocam(a, b, c, d) == tocam_antigo(a, b, c, d)


def test_problemas_poligono_igual_ao_antigo():
    r = random.Random(20261211)
    for _ in range(8000):
        p = _poligono(r, r.randint(3, 12), grade=r.choice((3, 6, 30)))
        assert pg.problemas_poligono(p) == problemas_antigo(p), p
    # polígonos simples grandes (estrela), com e sem um vértice encostado num lado distante
    for n in (20, 60, 150):
        estrela = [((3 + (k % 2)) * math.cos(2 * math.pi * k / n), (3 + (k % 2)) * math.sin(2 * math.pi * k / n))
                   for k in range(n)]
        assert pg.problemas_poligono(estrela) == problemas_antigo(estrela) == []
        torto = list(estrela)
        torto[n // 2] = (torto[0][0] * 0.5, torto[0][1] * 0.5)
        assert pg.problemas_poligono(torto) == problemas_antigo(torto)


def test_contido_e_sobreposicao_iguais_ao_antigo():
    r = random.Random(5)
    for _ in range(6000):
        g = r.choice((3, 6, 12))
        a, b = _poligono(r, r.randint(3, 8), g), _poligono(r, r.randint(3, 8), g)
        assert pg.contido_estritamente(a, b) == contido_antigo(a, b), (a, b)
        assert pg.se_sobrepoem(a, b) == sobrepoem_antigo(a, b), (a, b)
    externo = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
    for furo in ([(1.0, 1.0), (2.0, 1.0), (2.0, 2.0)], [(0.0, 1.0), (2.0, 1.0), (2.0, 2.0)],
                 [(TOL * 0.5, 1.0), (2.0, 1.0), (2.0, 2.0)], [(TOL * 3, 1.0), (2.0, 1.0), (2.0, 2.0)]):
        assert pg.contido_estritamente(furo, externo) == contido_antigo(furo, externo)


def test_caixa_do_poligono_e_a_triagem_do_ponto_no_poligono():
    r = random.Random(77)
    for _ in range(3000):
        poli = _poligono(r, r.randint(3, 7), grade=r.choice((3, 6)))
        cx = pg.caixa_do_poligono(poli)
        for _ in range(5):
            q = (_coord(r, 6), _coord(r, 6))
            if pg.fora_da_caixa(q, cx):
                assert ponto_no_poligono(q, poli) == FORA
    assert pg.caixa_do_poligono([]) is None
    assert pg.caixa_do_poligono([(0.0, 0.0), (math.nan, 1.0), (1.0, 1.0)]) is None
    assert not pg.fora_da_caixa((5.0, 5.0), None)


def test_linha_sobre_a_laje_igual_com_e_sem_caixas():
    from estructo.modelo import elementos as el

    def antiga(pontos, contorno, furos, divisoes=32):
        for (xa, ya), (xb, yb) in zip(pontos, pontos[1:]):
            for k in range(divisoes + 1):
                t = k / divisoes
                q = (xa + t * (xb - xa), ya + t * (yb - ya))
                if ponto_no_poligono(q, contorno) == FORA:
                    return False
                if any(ponto_no_poligono(q, f) == DENTRO for f in furos):
                    return False
        return True

    r = random.Random(3)
    contorno = [(0.0, 0.0), (10.0, 0.0), (10.0, 8.0), (0.0, 8.0)]
    furos = [[(x, y), (x + 0.6, y), (x + 0.6, y + 0.6), (x, y + 0.6)] for x in range(1, 9) for y in range(1, 7)]
    for _ in range(400):
        linha = [(r.uniform(-1, 11), r.uniform(-1, 9)) for _ in range(r.randint(2, 4))]
        if r.random() < 0.5:                 # ao longo das linhas entre as cubetas, encostando nelas
            y = r.choice((0.7, 1.6, 1.6 + TOL, 1.6 - TOL))
            linha = [(0.5, y), (9.5, y)]
        assert el._linha_sobre_a_laje(linha, contorno, furos) == antiga(linha, contorno, furos)


def test_ponto_no_poligono_igual_ao_antigo():
    def antigo(p, poligono):
        x, y = p
        if not poligono:
            return FORA
        for a, b in _arestas(poligono):
            if distancia_ponto_segmento(p, a, b) <= TOL:
                return pg.BORDA
        dentro = False
        for (x1, y1), (x2, y2) in _arestas(poligono):
            if (y1 > y) != (y2 > y):
                x_corte = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                if x_corte > x:
                    dentro = not dentro
        return DENTRO if dentro else FORA

    r = random.Random(9)
    for _ in range(4000):
        poli = _poligono(r, r.randint(3, 9), grade=r.choice((3, 6)))
        for _ in range(6):
            q = (_coord(r, 6), _coord(r, 6))
            assert ponto_no_poligono(q, poli) == antigo(q, poli), (q, poli)
