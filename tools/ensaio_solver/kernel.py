"""Ensaio do ADR-0009 (G04): kernel linear de barras espaciais por rigidez direta, só numpy. NÃO é o solver do
Estructo: protótipo para dar evidência ao ADR (o código de produção nasce em `estructo/` depois da aprovação).

Elemento de pórtico espacial de Euler-Bernoulli com 12 GL (ux, uy, uz, rx, ry, rz em cada nó), sem deformação por
cortante: matriz de rigidez local de McGuire, Gallagher & Ziemian, *Matrix Structural Analysis*, 2.ª ed., cap. 4;
transformação pelos cossenos diretores. Convenção proposta no ADR-0009 para unificar a D-92: o v_ref dá a referência
do z local (MODELO-ANALITICO 2.3, plano x–z), em todas as barras: z = v_ref projetado no plano normal a x, y = z × x.
Iy é a inércia em torno do y local e Iz em torno do z local, como em `geometria.secoes` (viga com v_ref = Z: Iy =
b·h³/12 é a flexão vertical). Hoje o gerador do pilar grava em v_ref o y local (D-92); no S.2 ele passa a gravar o z
local. Unidades do ADR-0001 (kN, m).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Barra:
    i: int
    j: int
    e: float          # kN/m²
    g: float          # kN/m²
    a: float          # m²
    iy: float         # m⁴, em torno do y local (flexão no plano x-z)
    iz: float         # m⁴, em torno do z local (flexão no plano x-y)
    j_t: float        # m⁴, torção
    v_ref: tuple[float, float, float] = (0.0, 0.0, 1.0)


@dataclass
class Modelo:
    nos: list[tuple[float, float, float]]
    barras: list[Barra]
    apoios: dict[int, tuple[bool, ...]] = field(default_factory=dict)   # nó → 6 GL presos
    cargas: dict[int, tuple[float, ...]] = field(default_factory=dict)  # nó → (Fx, Fy, Fz, Mx, My, Mz)


def rigidez_local(b: Barra, comprimento: float) -> np.ndarray:
    """McGuire, Gallagher & Ziemian, 2.ª ed., cap. 4 (elemento de pórtico espacial sem cortante)."""
    L = comprimento
    k = np.zeros((12, 12))
    ea, gj = b.e * b.a / L, b.g * b.j_t / L
    for p, q, s in ((0, 6, ea), (3, 9, gj)):
        k[p, p] = k[q, q] = s
        k[p, q] = k[q, p] = -s
    # flexão no plano x-y (uy, rz): Iz
    ez = b.e * b.iz
    for (u1, r1, u2, r2), ei, sinal in (((1, 5, 7, 11), ez, 1.0), ((2, 4, 8, 10), b.e * b.iy, -1.0)):
        c = np.array([[12 / L**3, 6 / L**2 * sinal, -12 / L**3, 6 / L**2 * sinal],
                      [6 / L**2 * sinal, 4 / L, -6 / L**2 * sinal, 2 / L],
                      [-12 / L**3, -6 / L**2 * sinal, 12 / L**3, -6 / L**2 * sinal],
                      [6 / L**2 * sinal, 2 / L, -6 / L**2 * sinal, 4 / L]]) * ei
        idx = (u1, r1, u2, r2)
        for a_, p in enumerate(idx):
            for b_, q in enumerate(idx):
                k[p, q] = c[a_, b_]
    return k


def rotacao(xi, xj, v_ref) -> np.ndarray:
    """Matriz 3×3 dos cossenos diretores: x local de i para j; z local = v_ref projetado no plano normal a x
    (Gram–Schmidt); y local = z × x."""
    x = np.asarray(xj, float) - np.asarray(xi, float)
    x /= np.linalg.norm(x)
    v = np.asarray(v_ref, float)
    z = v - (v @ x) * x
    if np.linalg.norm(z) < 1e-9 * max(np.linalg.norm(v), 1e-300):
        raise ValueError("v_ref paralelo ao eixo da barra")
    z /= np.linalg.norm(z)
    y = np.cross(z, x)
    return np.vstack([x, y, z])


def transformacao(r: np.ndarray) -> np.ndarray:
    t = np.zeros((12, 12))
    for k in range(4):
        t[3 * k:3 * k + 3, 3 * k:3 * k + 3] = r
    return t


def resolver(m: Modelo):
    """Monta, aplica os apoios por partição, resolve. Devolve (deslocamentos[n, 6], reações[n, 6], esforços nas pontas
    de cada barra no sistema local [12])."""
    n = len(m.nos)
    K = np.zeros((6 * n, 6 * n))
    dados = []
    for b in m.barras:
        xi, xj = np.asarray(m.nos[b.i]), np.asarray(m.nos[b.j])
        L = float(np.linalg.norm(xj - xi))
        kl = rigidez_local(b, L)
        t = transformacao(rotacao(xi, xj, b.v_ref))
        kg = t.T @ kl @ t
        gl = [6 * b.i + k for k in range(6)] + [6 * b.j + k for k in range(6)]
        K[np.ix_(gl, gl)] += kg
        dados.append((kl, t, gl))
    F = np.zeros(6 * n)
    for no, f in m.cargas.items():
        F[6 * no:6 * no + 6] += f
    preso = np.zeros(6 * n, dtype=bool)
    for no, r in m.apoios.items():
        preso[6 * no:6 * no + 6] = r
    livre = ~preso
    u = np.zeros(6 * n)
    u[livre] = np.linalg.solve(K[np.ix_(livre, livre)], F[livre])
    reacoes = K @ u - F
    reacoes[livre] = 0.0
    esforcos = [kl @ (t @ u[gl]) for kl, t, gl in dados]
    return u.reshape(n, 6), reacoes.reshape(n, 6), esforcos
