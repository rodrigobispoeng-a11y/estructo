"""Repartição da carga em plano pelas peças da estrutura metálica (MET.35, D-3590). Sem Qt.

O painel é um conjunto de faixas paralelas, cada uma biapoiada nas peças que ela cruza, como a chapa ou o painel que vence de uma terça à outra:
em cada vão da faixa a carga vai às duas peças vizinhas pela estática, e o que passa da última peça vai inteiro a ela. Ao longo de cada peça, a
carga por metro que resulta varia em linha reta entre as posições em que alguma coisa muda (vértice do painel, ponta ou cruzamento de peça).
"""
from __future__ import annotations

import math
from collections import defaultdict

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_3d as c3

FOLGA = 0.25                 # m: do eixo da peça ao plano da carga
MESMA_LINHA = 0.01           # m: peças juntas na faixa dividem a carga
QUASE_PARALELA = 0.05        # seno com a faixa abaixo do qual a peça não a apoia
DIVISOES = 8                 # do trecho em que a carga cobre só parte do vão da faixa
NAO_RECEBEM = (*bm.PASSAM, bm.CORRENTE, bm.MAO)


def _escalar(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _serve(carga, caminho) -> bool:
    if caminho.id in carga.nao_recebem or caminho.id in carga.recebem_tambem:         # D-4310: a escolha peça a peça manda na função
        return caminho.id not in carga.nao_recebem
    if carga.recebem:
        return carga.recebem == (caminho.funcao if caminho.tipo == "Barra" else caminho.tipo)
    return caminho.funcao not in NAO_RECEBEM


def _no_plano(carga, caminhos, todas: bool = False):
    """[(caminho, trecho)] das peças que estão no plano da carga e podem recebê-la; com `todas`, também das que ficam de fora."""
    n, o = c3.normal(carga.pontos), carga.pontos[0]
    return [(c, t) for c in caminhos if todas or _serve(carga, c) for t in c.trechos
            if all(abs(_escalar([x - y for x, y in zip(p, o)], n)) <= FOLGA for p in (t.a, t.b))]


def _dentro(carga, trechos):
    """Os de `trechos` que passam por dentro do painel ou pela borda dele, com o comprimento que fica nele."""
    from shapely.geometry import LineString, Polygon
    u, v = c3.no_plano(carga.pontos)
    painel = Polygon([(_escalar(p, u), _escalar(p, v)) for p in carga.pontos]).buffer(MESMA_LINHA)
    for c, t in trechos:
        n = painel.intersection(LineString([(_escalar(p, u), _escalar(p, v)) for p in (t.a, t.b)])).length
        if n > 2 * MESMA_LINHA:
            yield c, t, n


def no_painel(carga, caminhos) -> tuple[set[str], set[str]]:
    """Os ids das peças do painel: as que podem receber a carga e as que ficam de fora, pela função ou tiradas à mão."""
    recebem, fora = set(), set()
    for c, _t, _n in _dentro(carga, _no_plano(carga, caminhos, todas=True)):
        (recebem if _serve(carga, c) else fora).add(c.id)
    return recebem, fora


def direcao_das_faixas(carga, trechos) -> c3.Ponto3:
    """Paralela ao lado escolhido; na automática, perpendicular às peças que somam mais comprimento dentro do painel."""
    pontos = carga.pontos
    if carga.reparticao != c3.AUTOMATICA:
        a, b = pontos[carga.reparticao], pontos[(carga.reparticao + 1) % len(pontos)]
        return tuple((q - p) / math.dist(a, b) for p, q in zip(a, b))
    u, v = c3.no_plano(pontos)
    soma: dict[int, list[float]] = {}
    for _c, t, n in _dentro(carga, trechos):
        du, dv = _escalar(t.eixo, u), _escalar(t.eixo, v)
        angulo = math.atan2(dv, du) % math.pi
        grupo = round(math.degrees(angulo) / 5.0) % 36
        du, dv = (du, dv) if math.atan2(dv, du) >= 0 else (-du, -dv)
        alvo = soma.setdefault(grupo, [0.0, 0.0, 0.0])
        alvo[0], alvo[1], alvo[2] = alvo[0] + n, alvo[1] + n * du, alvo[2] + n * dv
    if not soma:
        return v
    _n, du, dv = max(soma.values(), key=lambda s: (round(s[0], 3), s[1]))
    m = math.hypot(du, dv)
    return tuple((-dv * a + du * b) / m for a, b in zip(u, v))


def repartir(carga, caminhos) -> tuple[dict, float]:
    """({(id, ocorrência): [(s0, w0, s1, w1)]}, kN sem peça que os receba). w em kN por metro de peça, na direção da carga."""
    trechos = _no_plano(carga, caminhos)
    r = direcao_das_faixas(carga, trechos)
    t = _transversal(carga, r)
    q = carga.valor * c3.fator_do_plano(carga)
    o = carga.pontos[0]

    def no(p):
        d = [x - y for x, y in zip(p, o)]
        return _escalar(d, t), _escalar(d, r)
    poligono = [no(p) for p in carga.pontos]
    lados = [(a, b) for a, b in zip(poligono, [*poligono[1:], poligono[0]]) if abs(a[0] - b[0]) > 1e-9]
    t0, t1 = min(p[0] for p in poligono), max(p[0] for p in poligono)
    linhas = []                                           # (ponta a, ponta b, peça, trecho): só as que atravessam as faixas
    for c, x in trechos:
        a, b = no(x.a), no(x.b)
        if abs(a[0] - b[0]) > QUASE_PARALELA * math.dist(a, b) and max(a[0], b[0]) > t0 + 1e-6 and min(a[0], b[0]) < t1 - 1e-6:
            linhas.append((a, b, (c.id, c.ocorrencia), x))
    marcas = {round(p[0], 9) for p in poligono}
    marcas |= {round(p[0], 9) for a, b, *_ in linhas for p in (a, b)}
    retas = [*lados, *((a, b) for a, b, *_ in linhas)]
    for i, (a, b) in enumerate(retas):
        for c, d in retas[max(i + 1, len(lados)):]:
            x = _cruzamento(a, b, c, d)
            if x is not None:
                marcas.add(round(x, 9))
    marcas = sorted(m for m in marcas if t0 - 1e-9 <= m <= t1 + 1e-9)
    saida, sobra = defaultdict(list), 0.0
    for m0, m1 in zip(marcas, marcas[1:]):
        if m1 - m0 < 1e-6:
            continue
        meio = (m0 + m1) / 2
        dentro = sorted((_em(a, b, meio), a, b) for a, b in lados if min(a[0], b[0]) < meio < max(a[0], b[0]))
        apoios = sorted(((_em(a, b, meio), k) for k, (a, b, *_ ) in enumerate(linhas) if min(a[0], b[0]) < meio < max(a[0], b[0])))
        partes = [((a, b), (c, d)) for (_x, a, b), (_y, c, d) in zip(dentro[::2], dentro[1::2])]
        if not apoios:
            sobra += q * sum((_em(*f, meio) - _em(*i, meio)) * (m1 - m0) for i, f in partes)
            continue
        parcial = any(not _cheia([_em(*i, meio), _em(*f, meio)], [x for x, _k in apoios]) for i, f in partes)
        n = DIVISOES if parcial else 1
        cortes = [m0 + (m1 - m0) * k / n for k in range(n + 1)]
        valores = [_reacoes(x, partes, [(k, linhas[k]) for _x, k in apoios], q) for x in cortes]
        for (x0, r0), (x1, r1) in zip(zip(cortes, valores), zip(cortes[1:], valores[1:])):
            for k in r0:
                if abs(r0[k]) < 1e-12 and abs(r1[k]) < 1e-12:
                    continue
                a, b, chave, trecho = linhas[k]
                por_metro = abs(b[0] - a[0]) / (trecho.s1 - trecho.s0)
                s0, s1 = (trecho.s0 + (trecho.s1 - trecho.s0) * (x - a[0]) / (b[0] - a[0]) for x in (x0, x1))
                pedaco = (s0, r0[k] * por_metro, s1, r1[k] * por_metro)
                saida[chave].append(pedaco if s0 < s1 else (*pedaco[2:], *pedaco[:2]))
    return {k: _emendar(v) for k, v in saida.items()}, sobra


def _transversal(carga, r) -> c3.Ponto3:
    return bm._vetorial(c3.normal(carga.pontos), r)  # noqa: SLF001


def _em(a, b, x: float) -> float:
    return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])


def _cruzamento(a, b, c, d) -> float | None:
    k0, k1 = ((q[1] - p[1]) / (q[0] - p[0]) for p, q in ((a, b), (c, d)))
    if abs(k0 - k1) < 1e-9:
        return None
    x = (c[1] - k1 * c[0] - a[1] + k0 * a[0]) / (k0 - k1)
    return x if max(min(a[0], b[0]), min(c[0], d[0])) < x < min(max(a[0], b[0]), max(c[0], d[0])) else None


def _cheia(parte, apoios) -> bool:
    """A carga começa e acaba em peças ou além delas: em cada vão a metade de cada lado é exata."""
    return all(x <= apoios[0] + MESMA_LINHA or x >= apoios[-1] - MESMA_LINHA or min(abs(x - y) for y in apoios) <= MESMA_LINHA for x in parte)


def _reacoes(x: float, partes, apoios, q: float) -> dict[int, float]:
    """kN por metro transversal em cada peça, na faixa de coordenada `x`."""
    onde = sorted((_em(linha[0], linha[1], x), k) for k, linha in apoios)
    grupos: list[tuple[float, list[int]]] = []
    for y, k in onde:
        if grupos and y - grupos[-1][0] <= MESMA_LINHA:
            grupos[-1][1].append(k)
        else:
            grupos.append((y, [k]))
    saida = {k: 0.0 for _y, k in onde}

    def por(g, w):
        for k in grupos[g][1]:
            saida[k] += w / len(grupos[g][1])
    for i, f in partes:
        p0, p1 = sorted((_em(*i, x), _em(*f, x)))
        por(0, q * max(0.0, min(p1, grupos[0][0]) - p0))
        por(-1, q * max(0.0, p1 - max(p0, grupos[-1][0])))
        for g, ((a, _), (b, _)) in enumerate(zip(grupos, grupos[1:])):
            u, v = max(a, p0), min(b, p1)
            if v > u:
                w, na_b = q * (v - u), ((u + v) / 2 - a) / (b - a)
                por(g, w * (1.0 - na_b))
                por(g + 1, w * na_b)
    return saida


def _emendar(trechos) -> list[tuple[float, float, float, float]]:
    """Os trechos em ordem, juntando os que seguem na mesma reta."""
    saida: list[tuple[float, float, float, float]] = []
    for s0, w0, s1, w1 in sorted(trechos):
        if saida:
            a0, v0, a1, v1 = saida[-1]
            if abs(a1 - s0) < 1e-6 and abs(v1 - w0) <= 1e-6 * max(1.0, abs(w0)) \
                    and abs((v1 - v0) * (s1 - s0) - (w1 - w0) * (a1 - a0)) <= 1e-6 * (s1 - s0) * (a1 - a0) * max(1.0, abs(w0)):
                saida[-1] = (a0, v0, s1, w1)
                continue
        saida.append((s0, w0, s1, w1))
    return saida


def pecas_que_recebem(carga, caminhos) -> set[str]:
    return {ident for ident, _o in repartir(carga, caminhos)[0]}
