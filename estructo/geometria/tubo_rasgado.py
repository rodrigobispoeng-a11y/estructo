"""O tubo com os rasgos por onde entram as chapas de nó (MET.22b10): a malha dele, aberto nas pontas, para o 3D e o IFC. Sem Qt.

Cada rasgo é de uma parede só: a chapa que atravessa o tubo inclinada corta as duas em lugares diferentes. Entre dois planos em que um rasgo começa
ou acaba a seção é a mesma, e a malha é a dela levada ao longo do eixo.
"""
from __future__ import annotations

import math
from itertools import pairwise

NO_LUGAR = 1e-6


def malha(contorno, vazio, comprimento: float, rasgos, linhas=()) -> tuple[list, list, list]:
    """(vértices (s, u, v), triângulos com a normal para fora, arestas a desenhar). `rasgos`: [(s0, s1, (u, v) na face da parede, (nu, nv) normal da
    chapa, largura)]. Tudo na mesma unidade. `linhas`: os índices do `contorno` que têm aresta ao longo do tubo, além dos rasgos: onde a dobra começa e acaba."""
    from shapely.geometry import Polygon

    from estructo.geometria.triangulacao import triangular
    faixas = [(max(0.0, min(s0, s1)), min(comprimento, max(s0, s1)), _faixa(p, n, largura)) for s0, s1, p, n, largura in rasgos]
    faixas = [f for f in faixas if f[1] - f[0] > NO_LUGAR]
    aneis = [_com_os_cortes(a, [f[2] for f in faixas]) for a in (contorno, vazio)]
    pontos = [p for a, _novos in aneis for p in a]
    cantos = {k for k, p in enumerate(pontos) if any(p in novos for _a, novos in aneis)} | (set(range(len(pontos))) if len(contorno) < 12 else set())
    das_linhas = {k for k, p in enumerate(aneis[0][0]) if p in {tuple(map(float, contorno[i])) for i in linhas}}
    cheio = Polygon(aneis[0][0], [aneis[1][0]])
    niveis = _sem_repetir([0.0, comprimento, *(s for f in faixas for s in f[:2])])
    secoes = []
    for a, b in pairwise(niveis):
        g = cheio
        for s0, s1, faixa in faixas:
            if s0 < (a + b) / 2 < s1:
                g = g.difference(faixa)
        secoes.append(g)

    def aneis_de(g) -> list[list[int]]:
        """Os contornos por índice de `pontos`: o de fora anti-horário e o furo ao contrário, com todos os pontos que caem nos lados."""
        from shapely.geometry.polygon import orient
        saida = []
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon" and q.area > NO_LUGAR ** 2:
                q = orient(q)
                saida.append([_passando(pontos, r.coords[:-1]) for r in (q.exterior, *q.interiors)])
        return saida
    n, triangulos, arestas = len(pontos), [], set()

    def tampar(g, j: int, para_a_frente: bool) -> None:
        for fora, *furos in aneis_de(g):
            ordem = [k for r in (fora, *furos) for k in r]
            _pts, tris = triangular([pontos[k] for k in fora], [[pontos[k] for k in f] for f in furos])
            for t in tris:
                a, b, c = (ordem[k] + j * n for k in t)
                triangulos.append((a, b, c) if para_a_frente else (a, c, b))
            for r in (fora, *furos):
                arestas.update((min(a, b) + j * n, max(a, b) + j * n) for a, b in _lados(r))
    tampar(secoes[0], 0, False)
    tampar(secoes[-1], len(secoes), True)
    for j, (antes, depois) in enumerate(pairwise(secoes), 1):
        tampar(antes.difference(depois), j, True)
        tampar(depois.difference(antes), j, False)
    for j, g in enumerate(secoes):
        for r in (r for q in aneis_de(g) for r in q):
            for k, (a, b) in enumerate(_lados(r)):
                triangulos += [(a + j * n, b + j * n, b + (j + 1) * n), (a + j * n, b + (j + 1) * n, a + (j + 1) * n)]
                if a in das_linhas or a in cantos and _quebra(pontos[r[k - 1]], pontos[a], pontos[b]) > math.radians(20.0):
                    arestas.add((a + j * n, a + (j + 1) * n))
    usados = sorted({k for t in triangulos for k in t})
    novo = {k: i for i, k in enumerate(usados)}
    return [(niveis[k // n], *pontos[k % n]) for k in usados], [tuple(novo[k] for k in t) for t in triangulos], \
        [(novo[a], novo[b]) for a, b in sorted(arestas) if a in novo and b in novo]


def _faixa(p, normal, largura: float):
    """O que a chapa tira da parede em que está `p`: do meio do tubo para fora."""
    from shapely.geometry import Polygon
    m = math.hypot(*normal)
    nu, nv = normal[0] / m, normal[1] / m
    wu, wv = -nv, nu
    if wu * p[0] + wv * p[1] < 0:
        wu, wv = -wu, -wv
    no_plano, longe = p[0] * nu + p[1] * nv, 4.0 * math.hypot(*p)
    return Polygon([((no_plano + x) * nu + y * wu, (no_plano + x) * nv + y * wv) for x, y in
                    ((-largura / 2, 0.0), (largura / 2, 0.0), (largura / 2, longe), (-largura / 2, longe))])


def _com_os_cortes(anel, faixas) -> tuple[list, set]:
    """O anel com os pontos em que as bordas dos rasgos o cruzam, e quais são eles."""
    from shapely.geometry import LineString
    pts, novos = [tuple(map(float, p)) for p in anel], set()
    for faixa in faixas:
        for a, b in pairwise(faixa.exterior.coords):
            borda = LineString([a, b])
            for k in range(len(pts) - 1, -1, -1):
                p, q = pts[k], pts[(k + 1) % len(pts)]
                corte = borda.intersection(LineString([p, q]))
                if corte.geom_type != "Point":
                    continue
                c = (corte.x, corte.y)
                perto = next((x for x in (p, q) if math.dist(x, c) < NO_LUGAR), None)
                if perto is None:
                    pts.insert(k + 1, c)
                novos.add(perto or c)
    return pts, novos


def _passando(pontos, anel) -> list[int]:
    """Os índices do anel, com os pontos que estão no meio dos lados dele: sem eles duas faces vizinhas não se casam."""
    saida = []
    for a, b in zip(anel, (*anel[1:], anel[0])):
        L = math.dist(a, b)
        if L < NO_LUGAR:
            continue
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        no_lado = []
        for k, p in enumerate(pontos):
            x, y = p[0] - a[0], p[1] - a[1]
            s = x * d[0] + y * d[1]
            if -NO_LUGAR < s < L - NO_LUGAR and abs(x * d[1] - y * d[0]) < NO_LUGAR:
                no_lado.append((s, k))
        saida += [k for _s, k in sorted(no_lado) if not saida or k != saida[-1]]
    return saida


def _lados(anel):
    return zip(anel, (*anel[1:], anel[0]))


def _quebra(a, b, c) -> float:
    u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
    return abs(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))


def _sem_repetir(ss) -> list[float]:
    saida: list[float] = []
    for s in sorted(ss):
        if not saida or s - saida[-1] > NO_LUGAR:
            saida.append(s)
    return saida
