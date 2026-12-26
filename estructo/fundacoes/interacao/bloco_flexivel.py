"""SE.3c: o bloco sobre estacas flexível, em malha, entre os nós dos pilares e as cabeças das estacas. Sem Qt.

Como no programa de referência (exemplo processado de 24/12/2026, D-2880): bloco retangular dividido em barras nas duas direções, cada uma com
a largura da faixa dela e a altura do bloco, sem deformação por cortante e com a inércia à torção dividida por 4; o pilar e cada estaca se
ligam por braços muito rígidos aos nós da malha dentro da seção deles. A malha fica na cota das cabeças.

SE.3f3: com vários pilares, cada um tem o próprio nó, e o bloco flete também entre eles (D-2881).

A malha é condensada nos seis graus dos nós dos pilares e das cabeças (estática, exata no meio linear); a `discretizada.Subestrutura` soma as
estacas e condensa o resto no nó (ADR-0021). A mesma malha serve às molas mínimas, às máximas e a todas as voltas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from estructo.analitico.solver import nucleo as nu
from estructo.geometria import poligonos as pg
from estructo.geometria.secoes import j_retangulo

DIVISOES = 11                            # em cada direção, no mínimo
CELULA = 0.60                            # maior divisão, em diâmetros da estaca: toda estaca tem nó da malha dentro dela
DIVISOR_TORCAO = 4.0
RIGIDO = 1e4                             # rigidez do braço (kN/m e kN·m/rad) ÷ módulo do concreto (kPa)
G_E = 0.4                                # NBR 6118:2023, 8.2.9
RETO = 1e-3                              # desvio aceito no esquadro do contorno


@dataclass(frozen=True)
class Barra:
    i: int                               # nós, nesta ordem: os dos pilares, as cabeças das estacas e os da malha
    j: int
    largura: float                       # m; 0 no braço rígido
    altura: float

    @property
    def rigida(self) -> bool:
        return self.largura == 0.0

    @property
    def propriedades(self) -> tuple[float, float, float, float]:
        """(A, Iy de flexão vertical, Iz, J), m² e m⁴."""
        b, h = self.largura, self.altura
        return b * h, b * h ** 3 / 12.0, h * b ** 3 / 12.0, j_retangulo(b, h) / DIVISOR_TORCAO


@dataclass(frozen=True, eq=False)
class Malha:
    nos: np.ndarray                      # n × 3, m, no edifício
    barras: tuple[Barra, ...]
    estacas: int
    divisoes: tuple[int, int]
    e: float                             # kPa
    k: np.ndarray                        # rigidez nos graus dos pilares e das cabeças, sem as estacas
    f: np.ndarray                        # as forças neles do peso unitário do bloco (1 kN)
    _t: np.ndarray                       # leva os deslocamentos deles aos da malha
    _w: np.ndarray                       # os da malha com o peso unitário e eles presos
    pilares: int = 1                     # nós de ligação

    def deslocamentos(self, retidos: np.ndarray, peso: float) -> np.ndarray:
        """n × 6 de todos os nós, pelos dos pilares e das cabeças e o peso do bloco (kN)."""
        return np.concatenate((retidos, self._t @ retidos + peso * self._w)).reshape(-1, 6)


def retangulo(contorno) -> tuple[tuple[float, float], tuple[float, float], float, float] | None:
    """(canto, direção do 1º lado, 1º lado, 2º lado) do contorno retangular, em qualquer giro; None nos outros."""
    p = [tuple(map(float, q)) for q in contorno]
    escala = pg.area(p)
    p = [q for a, q, c in zip(p[-1:] + p[:-1], p, p[1:] + p[:1]) if pg.area([a, q, c]) > 1e-6 * escala]     # sem os do meio dos lados
    if len(p) != 4:
        return None
    a, b, c, d = map(np.array, p)
    u, v = b - a, d - a
    lx, ly = float(np.hypot(*u)), float(np.hypot(*v))
    if min(lx, ly) <= 0.0 or abs(u @ v) > RETO * lx * ly or np.hypot(*(a + u + v - c)) > RETO * max(lx, ly):
        return None
    if u[0] * v[1] < u[1] * v[0]:                     # horário: troca os lados para o 2º ficar à esquerda do 1º
        u, v, lx, ly = v, u, ly, lx
    return tuple(a), tuple(u / lx), lx, ly


def divisoes(lado: float, diametro: float) -> int:
    return max(DIVISOES, math.ceil(lado / (CELULA * diametro) - 1e-9))


def malha(contorno, altura: float, e: float, nos, secoes, estacas, z: float) -> Malha:
    """`contorno`, `secoes` (os polígonos dos pilares) e `estacas` [(x, y, diâmetro)] em m, no edifício; `nos`: (x, y, z) do nó de cada seção, na mesma
    ordem, ou um só para todas elas; `z`: cota das cabeças; `e` em kPa. ValueError com o motivo no bloco que não é retangular."""
    if len(nos) > 1 and len(nos) != len(secoes):
        raise ValueError("um nó de ligação para cada pilar do bloco")
    r = retangulo(contorno)
    if r is None:
        raise ValueError("bloco flexível só com contorno retangular")
    
    def curto(q):
        return tuple(round(float(v), 6) for v in q)

    return _malha(tuple(curto(q) for q in r[:2]), curto(r[2:]), round(float(altura), 6), float(e), tuple(curto(q) for q in nos),
                  tuple(tuple(curto(q) for q in s) for s in secoes), tuple(curto(q) for q in estacas), round(float(z), 6))


@lru_cache(maxsize=256)
def _malha(eixo, lados, altura, e, dos_pilares, secoes, estacas, z) -> Malha:
    (ox, oy), (cx, cy) = eixo
    lx, ly = lados
    menor = min(d for _x, _y, d in estacas)
    nx, ny = divisoes(lx, menor), divisoes(ly, menor)
    dx, dy = lx / nx, ly / ny
    n_pilares = len(dos_pilares)
    n0 = n_pilares + len(estacas)

    def indice(i: int, j: int) -> int:
        return n0 + j * (nx + 1) + i
    planos = [(ox + i * dx * cx - j * dy * cy, oy + i * dx * cy + j * dy * cx) for j in range(ny + 1) for i in range(nx + 1)]
    nos = np.array([*dos_pilares, *((x, y, z) for x, y, _d in estacas), *((x, y, z) for x, y in planos)])
    barras = [Barra(indice(i, j), indice(i + 1, j), dy / (2.0 if j in (0, ny) else 1.0), altura) for j in range(ny + 1) for i in range(nx)]
    barras += [Barra(indice(i, j), indice(i, j + 1), dx / (2.0 if i in (0, nx) else 1.0), altura) for i in range(nx + 1) for j in range(ny)]
    locais = [((x - ox) * cx + (y - oy) * cy, (y - oy) * cx - (x - ox) * cy) for x, y in planos]

    def celula(k: int):
        u, v = locais[k]
        cantos = ((-dx, -dy), (dx, -dy), (dx, dy), (-dx, dy))
        return [(ox + (u + a / 2.0) * cx - (v + b / 2.0) * cy, oy + (u + a / 2.0) * cy + (v + b / 2.0) * cx) for a, b in cantos]
    # o pilar: os nós cuja célula encosta na seção dele; sem seção conhecida, os da célula do nó
    for i, no in enumerate(dos_pilares):
        alvo = [s for s in (secoes if n_pilares == 1 else secoes[i:i + 1]) if len(s) > 2]
        do_pilar = [k for k in range(len(planos)) if any(pg.area_comum(celula(k), s) > 1e-9 for s in alvo)] or _perto(planos, no[:2])
        barras += [Barra(i, n0 + k, 0.0, 0.0) for k in do_pilar]
    for q, (x, y, d) in enumerate(estacas, n_pilares):
        dentro = [k for k, p in enumerate(planos) if math.dist(p, (x, y)) <= d / 2.0] or _perto(planos, (x, y))
        barras += [Barra(q, n0 + k, 0.0, 0.0) for k in dentro]
    area = np.array([(1.0 if 0 < j < ny else 0.5) * (1.0 if 0 < i < nx else 0.5) for j in range(ny + 1) for i in range(nx + 1)])
    return _condensar(nos, tuple(barras), n_pilares, len(estacas), (nx, ny), e, area / area.sum())


def _perto(planos, p) -> list[int]:
    return sorted(range(len(planos)), key=lambda k: (round(math.dist(planos[k], p), 6), k))[:4]


def _rigidez(b: Barra, nos, e: float) -> np.ndarray:
    """12 × 12 nos eixos do edifício."""
    if b.rigida:                         # u_j = u_i + θ_i × r e θ_j = θ_i, com a folga de uma mola muito rígida
        x, y, z = nos[b.j] - nos[b.i]
        c = np.hstack((-np.eye(6), np.eye(6)))
        c[:3, 3:6] = [[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]]
        return RIGIDO * e * c.T @ c
    a, iy, iz, jt = b.propriedades
    rot = np.kron(np.eye(4), nu.eixos(nos[b.i], nos[b.j], (0.0, 0.0, 1.0)))
    el = nu.Elemento(b.i, b.j, e=e, g=G_E * e, a=a, iy=iy, iz=iz, jt=jt)
    return rot.T @ nu.rigidez_local(el, math.dist(nos[b.i], nos[b.j])) @ rot


def _condensar(nos, barras, n_pilares: int, n_estacas: int, div, e: float, pesos) -> Malha:
    linhas, colunas, valores = [], [], []
    for b in barras:
        gl = np.concatenate((np.arange(6) + 6 * b.i, np.arange(6) + 6 * b.j))
        linhas.append(np.repeat(gl, 12))
        colunas.append(np.tile(gl, 12))
        valores.append(_rigidez(b, nos, e).ravel())
    n, r = 6 * len(nos), 6 * (n_pilares + n_estacas)
    k = sp.csc_matrix((np.concatenate(valores), (np.concatenate(linhas), np.concatenate(colunas))), shape=(n, n))
    carga = np.zeros(n - r)
    carga[2::6] = -np.asarray(pesos)
    fator, k_mr = splu(k[r:, r:]), k[r:, :r].toarray()
    t = -fator.solve(k_mr)
    retida = k[:r, :r].toarray() + k_mr.T @ t
    return Malha(nos, barras, n_estacas, div, e, (retida + retida.T) / 2.0, t.T @ carga, t, fator.solve(carga), n_pilares)
