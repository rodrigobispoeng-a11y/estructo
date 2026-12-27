"""TK.4d (D-3651): a barra que mudou de forma ou de comprimento no Tekla, levada ao ferro desenhado no detalhe. Sem Qt.

O detalhe mostra a barra estendida, num lugar qualquer da folha e virada como convém. O desenho dela e a barra do 3D têm os mesmos trechos: é por
eles que se acha como uma vira a outra, e a mudança feita na barra vai para o desenho com esse mesmo giro. Pontos do 3D em mm, no sistema do
detalhe; pontos do desenho em m.
"""
from __future__ import annotations

import math

from estructo.desenho.comandos_documento import ComandoRecusado

RETA = 25.0               # mm: o desvio da emenda (a barra ao lado da outra) não é dobra
FOLGA = 25.0              # mm: a medida externa do desenho contra a do eixo
JUNTO = 40.0              # mm: até onde o vértice que não mudou anda com a troca de bitola e o arredondamento
ALINHADO = 2.0            # mm: o desvio do arredondamento do canto; o trecho que só cresceu não entorta
OUTRO_DESENHO = "o desenho mostra esta barra de outro jeito; mude no detalhe"


def _sub(a, b):
    return tuple(p - q for p, q in zip(a, b))


def _esc(a, b) -> float:
    return sum(p * q for p, q in zip(a, b))


def _unit(v):
    n = math.sqrt(_esc(v, v)) or 1.0
    return tuple(c / n for c in v)


def trechos_retos(pontos, tol: float = RETA) -> list:
    """Os vértices de fato dobrados: sem os desvios menores que `tol` (Douglas-Peucker)."""
    if len(pontos) < 3:
        return list(pontos)
    a, b = pontos[0], pontos[-1]
    u, d = _unit(_sub(b, a)), math.dist(a, b)

    def fora(p):
        t = min(max(_esc(_sub(p, a), u), 0.0), d)
        return math.dist(p, [c + t * k for c, k in zip(a, u)])
    k = max(range(1, len(pontos) - 1), key=lambda i: fora(pontos[i]))
    if fora(pontos[k]) <= tol:
        return [a, b]
    return trechos_retos(pontos[:k + 1], tol)[:-1] + trechos_retos(pontos[k:], tol)


def _base(minha, nova) -> tuple:
    """(origem, e1, e2) do plano das duas barras; e2 é None se as duas são retas."""
    e1 = _unit(_sub(minha[1], minha[0]))
    e2 = None
    for pts in (minha, nova):
        for p, q in zip(pts, pts[1:]):
            v = _sub(q, p)
            r = tuple(c - _esc(v, e1) * k for c, k in zip(v, e1))
            if math.sqrt(_esc(r, r)) > RETA and e2 is None:
                e2 = _unit(r)
    o = minha[0]
    for p in (*minha, *nova):
        v = _sub(p, o)
        r = [c - _esc(v, e1) * k for c, k in zip(v, e1)]
        if e2 is not None:
            r = [c - _esc(v, e2) * k for c, k in zip(r, e2)]
        if e2 is not None and math.hypot(*r) > FOLGA:
            raise ComandoRecusado("a barra saiu do plano em que está desenhada; mude no detalhe")
    return o, e1, e2


def _par(minha, nova) -> tuple[list, int]:
    """(a nova no sentido da minha, i): o vértice j da minha é o j + i da nova; os dois mais parecidos dão o encaixe."""
    melhor = None
    for sentido in (nova, nova[::-1]):
        for i in range(-len(minha) + 2, len(sentido) - 1):
            js = [j for j in range(len(minha)) if 0 <= j + i < len(sentido)]
            perto = sum(math.dist(minha[j], sentido[j + i]) <= JUNTO for j in js)
            custo = (-len(js), -perto, sum(math.dist(minha[j], sentido[j + i]) for j in js))
            if melhor is None or custo < melhor[0]:
                melhor = custo, sentido, i
    return list(melhor[1]), melhor[2]


def _positiva(v) -> float:
    return 1.0 if v[max(range(len(v)), key=lambda k: abs(v[k]))] > 0 else -1.0


def _giro(plano, desenho, escala: float):
    """A parte linear (2 × 2) que leva o plano da barra ao desenho, com os vértices na mesma ordem; e o maior erro, em mm."""
    n = len(plano)
    ca, cb = ([sum(p[k] for p in q) / n for k in (0, 1)] for q in (plano, desenho))
    melhor = None
    for espelho in (1.0, -1.0):
        s = c = 0.0
        for p, q in zip(plano, desenho):
            x, y = p[0] - ca[0], (p[1] - ca[1]) * espelho
            u, v = (q[0] - cb[0]) * 1000.0 / escala, (q[1] - cb[1]) * 1000.0 / escala
            c += x * u + y * v
            s += x * v - y * u
        a = math.atan2(s, c)
        m = (math.cos(a), -math.sin(a) * espelho, math.sin(a), math.cos(a) * espelho)
        erro = max(math.dist((m[0] * (p[0] - ca[0]) + m[1] * (p[1] - ca[1]), m[2] * (p[0] - ca[0]) + m[3] * (p[1] - ca[1])),
                             ((q[0] - cb[0]) * 1000.0 / escala, (q[1] - cb[1]) * 1000.0 / escala)) for p, q in zip(plano, desenho))
        if melhor is None or erro < melhor[1] - 1e-6:
            melhor = m, erro
    return melhor


def no_desenho(minha, nova, desenho, escala: float = 1.0) -> tuple[list, int]:
    """(os vértices do ferro desenhado com a mudança que levou a barra `minha` à `nova`, i): o vértice j do desenho de antes é o j + i do novo."""
    minha, nova = trechos_retos(minha), trechos_retos(nova)
    desenho = [tuple(map(float, p)) for p in desenho]
    if len(minha) != len(desenho):
        raise ComandoRecusado(OUTRO_DESENHO)
    nova, i = _par(minha, nova)
    o, e1, e2 = _base(minha, nova)

    def plano(p):
        v = _sub(p, o)
        return _esc(v, e1), _esc(v, e2) if e2 is not None else 0.0
    a, b = [plano(p) for p in minha], [plano(p) for p in nova]
    if len(minha) == 2:                                     # reta: x, y e z crescem para a direita e para cima na folha
        if abs(math.dist(*minha) - math.dist(*desenho) * 1000.0 / escala) > FOLGA:
            raise ComandoRecusado(OUTRO_DESENHO)
        d = _unit(_sub(desenho[1], desenho[0]))
        if _positiva(e1) != _positiva(d):
            d = (-d[0], -d[1])
        lado = _positiva((-d[1], d[0])) * (_positiva(e2) if e2 is not None else 1.0)
        m = (d[0], -d[1] * lado, d[1], d[0] * lado)
        ao_contrario = _esc(_sub(desenho[1], desenho[0]), d) < 0
    else:
        (m, erro), (volta, erro_volta) = _giro(a, desenho, escala), _giro(a, desenho[::-1], escala)
        ao_contrario = erro_volta < erro - 1e-6
        if min(erro, erro_volta) > FOLGA:
            raise ComandoRecusado(OUTRO_DESENHO)
        m = volta if ao_contrario else m
    if ao_contrario:
        desenho = desenho[::-1]

    def levar(v):
        return (m[0] * v[0] + m[1] * v[1]) * escala / 1000.0, (m[2] * v[0] + m[3] * v[1]) * escala / 1000.0
    saida = [None] * len(nova)
    for j, p in enumerate(desenho):
        if 0 <= j + i < len(nova):
            d = levar(_sub(b[j + i], a[j]))
            for q in desenho[max(j - 1, 0):j] + desenho[j + 1:j + 2]:           # o trecho que só cresceu continua no alinhamento
                u = _unit(_sub(q, p))
                if abs(d[0] * u[1] - d[1] * u[0]) * 1000.0 / escala <= ALINHADO:
                    t = _esc(d, u)
                    d = (t * u[0], t * u[1])
            saida[j + i] = (p[0] + d[0], p[1] + d[1])
    comuns = [k for k, p in enumerate(saida) if p is not None]
    for k in range(len(nova)):
        if saida[k] is None:                                # o trecho que não existia: a partir do vértice comum mais perto
            c = min(comuns, key=lambda q: abs(q - k))
            d = levar(_sub(b[k], b[c]))
            saida[k] = (saida[c][0] + d[0], saida[c][1] + d[1])
    if ao_contrario:
        saida, i = saida[::-1], len(nova) - len(minha) - i
    return [(round(float(x), 5), round(float(y), 5)) for x, y in saida], i
