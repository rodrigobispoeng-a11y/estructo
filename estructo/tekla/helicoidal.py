"""A escada helicoidal no Tekla (TK.3c, D-3330): uma placa por fatia de até 2,5° de cada degrau, cortada embaixo por dois planos. Sem Qt.

O fundo da escada é um helicoide, que não é plano. Em cada fatia ele vai como dois triângulos, dobrados na diagonal que deixa a peça convexa
(os dois cortes tiram o que passa embaixo) e com os cantos nas mesmas cotas das fatias vizinhas: sem ressalto entre elas. A cota de todo o fundo
é acertada por igual, para o volume somado ser o da escada (`escadas_giro.volume`).

Na volta, as placas dão o centro, os raios, o giro, os degraus e, pelo volume, a espessura.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from estructo.modelo import escadas_giro as eg
from estructo.tekla.malhas import Placa

TIPO = "Escada helicoidal"
PASSO = math.radians(2.5)  # a fatia: com 5°, o fundo em dois triângulos desce até 3 cm na borda de dentro
FOLGA = 0.02              # m: a placa passa do fundo, e os planos cortam nele
TOL = 0.005               # m, na leitura


def _fatias(r):
    """(θ inicial, θ final, degrau de 1 a n) de cada fatia."""
    n, total = eg.numero_de_degraus(r)[0], eg.angulo(r)
    m = max(1, math.ceil(total / n / PASSO - 1e-9))
    return [(total * i / (n * m), total * (i + 1) / (n * m), i // m + 1) for i in range(n * m)]


def _plano(p, q, s) -> tuple[np.ndarray, float]:
    """z = a·x + b·y + c pelos três pontos: ((a, b), c)."""
    m = np.array([[*k[:2], 1.0] for k in (p, q, s)])
    a, b, c = np.linalg.solve(m, [k[2] for k in (p, q, s)])
    return np.array([a, b]), float(c)


def _fundo(cantos) -> list[tuple]:
    """Os dois triângulos do quadrilátero, pela diagonal em que cada plano passa por baixo do quarto canto."""
    a, b, c, d = cantos
    n, k = _plano(a, b, c)
    return [(a, b, c), (a, c, d)] if n @ d[:2] + k <= d[2] else [(a, b, d), (b, c, d)]


def _area(t) -> float:
    (ax, ay), (bx, by), (cx, cy) = (q[:2] for q in t)
    return abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2


def placas(r, pe: float) -> list[tuple[Placa, float]]:
    """As placas da escada `r`, com o pé na cota `pe`, da partida à chegada. Cada uma com o volume (m³). O
    contorno começa no canto de fora do começo da fatia."""
    n, total = eg.numero_de_degraus(r)[0], eg.angulo(r)
    c, g = n * float(r.espelho) / total, eg.para_planta(r)
    raios = float(r.raio) + float(r.largura) / 2, float(r.raio) - float(r.largura) / 2

    def canto(raio, fi):
        return (*g(*eg._no_arco(r, raio, fi)), pe + fi * c - float(r.espessura) * math.hypot(1.0, c / raio))
    pecas, volume, area = [], 0.0, 0.0
    for a, b, k in _fatias(r):
        cantos = [canto(raios[0], a), canto(raios[0], b), canto(raios[1], b), canto(raios[1], a)]
        topo, fundo = pe + k * float(r.espelho), _fundo(cantos)
        for t in fundo:
            volume += _area(t) * (topo - sum(q[2] for q in t) / 3)
            area += _area(t)
        pecas.append((cantos, topo, fundo))
    desce = (eg.volume(r) - volume) / area
    saida = []
    for cantos, topo, fundo in pecas:
        base = min(q[2] for q in cantos) - desce - FOLGA
        planos = []
        for t in fundo:
            (a, b), _c = _plano(*t)
            m = math.sqrt(1 + a * a + b * b)
            planos.append(((*t[0][:2], t[0][2] - desce), (float(a / m), float(b / m), -1.0 / m)))
        concreto = sum(_area(t) * (topo + desce - sum(q[2] for q in t) / 3) for t in fundo)
        saida.append((Placa(tuple((*q[:2], (topo + base) / 2) for q in cantos), (), (0.0, 0.0, 1.0), topo - base, tuple(planos)), concreto))
    return saida


# ------------------------------------------------------------------------------------------------------------- na volta
@dataclass
class Lida:
    """Os campos de `elementos.Escada` tirados das placas; `pe`: a cota do pé (m)."""
    campos: dict
    pe: float
    subida: float


def identificacao(escada: str, k: int, total: int) -> str:
    """A da placa `k`. Leva o total, para a falta das últimas aparecer na volta."""
    return f"{escada}~{k}-{total}"


def _parte(ident: str) -> tuple[int, int]:
    """(placa, total); (0, 0) fora do que `identificacao` escreve."""
    k, _t, total = str(ident).rpartition("~")[2].partition("-")
    return (int(k), int(total)) if k.isdigit() and total.isdigit() else (0, 0)


def _radiais(contorno) -> tuple | None:
    """Os dois lados radiais da fatia: os opostos de mesmo comprimento (os outros dois são as cordas de fora e de dentro)."""
    if len(contorno) != 4:
        return None
    lados = [(contorno[k], contorno[(k + 1) % 4]) for k in range(4)]
    c = [math.dist(*q) for q in lados]
    a, b = (0, 2) if abs(c[0] - c[2]) < abs(c[1] - c[3]) else (1, 3)
    return (lados[a], lados[b]) if abs(c[a] - c[b]) < TOL else None


def ler(pecas: list[dict]) -> Lida | None:
    """A escada das placas lidas do Tekla; None quando falta alguma ou quando elas não formam mais uma helicoidal."""
    fatias = []
    for d in sorted(pecas, key=lambda q: _parte(q.get("id"))):
        contorno = [[c / 1000.0 for c in q["p"]] for q in d.get("contorno", ())]
        radiais = _radiais([q[:2] for q in contorno])
        if radiais is None or max(q[2] for q in contorno) - min(q[2] for q in contorno) > TOL:
            return None
        fatias.append((radiais, d["maximo"][2] / 1000.0, float(d.get("volume") or 0.0) / 1e9))
    n = len(fatias)
    if n < 2 or sorted(_parte(q.get("id")) for q in pecas) != [(k, n) for k in range(1, n + 1)]:
        return None
    # o centro: o ponto comum às retas dos lados radiais
    m, v = np.zeros((2, 2)), np.zeros(2)
    for lados, _z, _v in fatias:
        for p, q in lados:
            u = np.subtract(q, p) / math.dist(p, q)
            k = np.eye(2) - np.outer(u, u)
            m, v = m + k, v + k @ np.array(p)
    if abs(np.linalg.det(m)) < 1e-6:
        return None
    centro = np.linalg.solve(m, v)
    raios, meios = ([], []), []
    for lados, _z, _v in fatias:
        soma = np.zeros(2)
        for lado in lados:
            perto, longe = sorted(math.dist(q, centro) for q in lado)
            raios[0].append(perto)
            raios[1].append(longe)
            soma = soma + sum(np.subtract(q, centro) for q in lado)
        meios.append(math.atan2(soma[1], soma[0]))
    if any(max(q) - min(q) > TOL for q in raios):
        return None
    r0, r1 = (sum(q) / len(q) for q in raios)
    passos = [math.remainder(b - a, 2 * math.pi) for a, b in zip(meios, meios[1:])]
    sentido = 1.0 if sum(passos) > 0 else -1.0
    if max(passos) - min(passos) > TOL / r1 * 2 or sentido * min(passos, key=abs) <= 0:      # faltam fatias, ou alguma saiu do lugar
        return None
    passo = sum(passos) / len(passos)
    topos = [z for _l, z, _v in fatias]
    degraus = defaultdict(int)
    for z in topos:
        degraus[round((z - topos[0]) / TOL)] += 1
    n = len(degraus)
    if n < 2 or len(set(degraus.values())) != 1 or any(b < a - TOL for a, b in zip(topos, topos[1:])):
        return None
    espelho = (topos[-1] - topos[0]) / (n - 1)
    giro, raio, largura = abs(passo) * len(fatias), (r0 + r1) / 2, r1 - r0
    inicio = meios[0] - passo / 2
    p = centro + raio * np.array([math.cos(inicio), math.sin(inicio)])
    u = sentido * np.array([-math.sin(inicio), math.cos(inicio)])
    campos = {"tipo": "Helicoidal", "giro": "Esquerda" if sentido > 0 else "Direita", "raio": round(raio, 4), "largura": round(largura, 4),
              "espelho": round(espelho, 6), "piso": round(giro * raio / n, 6),
              "pontos": [tuple(round(float(c), 6) for c in p), tuple(round(float(c), 6) for c in p + u)]}
    espessura = _espessura(n, espelho, giro, r0, r1, sum(q[2] for q in fatias))
    if espessura is None:
        return None
    return Lida({**campos, "espessura": espessura}, topos[0] - espelho, n * espelho)


def _espessura(n: int, espelho: float, giro: float, r0: float, r1: float, volume: float) -> float | None:
    """O inverso de `escadas_giro.volume`, que cresce em proporção com a espessura."""
    c = n * espelho / giro

    def primitiva(r):
        return (r * math.hypot(r, c) + c * c * math.asinh(r / c)) / 2
    h = (volume - giro * (r1 * r1 - r0 * r0) / 2 * espelho / 2) / (giro * (primitiva(r1) - primitiva(r0)))
    return round(h, 4) if h > 0.01 else None
