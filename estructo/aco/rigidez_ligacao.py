"""MET.15: rigidez à rotação da ligação, da análise por elementos finitos (NBR 8800:2024, 6.1.2). Sem Qt; numpy.

O giro da ligação é o da ponta da barra carregada na análise menos o que as barras dariam sozinhas, ligadas num nó rígido, pela teoria de vigas com a
deformação por cortante. O que sobra é o que o pórtico, feito de barras, não vê: chapas, parafusos, soldas e a deformação local das paredes. A rigidez
é o momento dividido por esse giro, a secante de Sj e de Sj,ini. Comparação com o programa de referência na D-3230.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

NU = 0.3
ROTULADA, SEMIRRIGIDA, RIGIDA, NAO_MEDIDA = "Rotulada", "Semirrígida", "Rígida", "Não medida"
LIMITE_ROTULADA, LIMITE_RIGIDA, LIMITE_RIGIDA_BASE = 0.5, 25.0, 30.0            # × EI/L; a da base é a da EN 1993-1-8, 5.2.2.5
MOMENTO_MINIMO = 0.01                                        # do momento de escoamento da barra: abaixo disso não há rigidez a medir
GIRO_CONTRARIO = 0.2                                         # do giro do limite de rígida: até aí é resíduo do desconto das barras
SEM_TORCAO = 1e-6
DESVIADA = 0.05
XZ, XY = "XZ", "XY"


@dataclass(frozen=True)
class Secao:
    """Das paredes modeladas no corte da barra: m², m⁴; `wy` e `wz`, módulos elásticos."""
    a: float
    iy: float
    iz: float
    j: float
    avy: float
    avz: float
    wy: float
    wz: float
    iyz: float = 0.0

    @property
    def desviada(self) -> bool:
        """Os eixos da barra não são os principais, como na cantoneira: um momento num plano gira a barra também no outro."""
        return abs(self.iyz) > DESVIADA * min(self.iy, self.iz)


@dataclass
class Rigidez:
    barra: str
    plano: str
    vao: float                                              # m
    momento: float                                          # kN·m, na parcela da carga que a ligação leva
    giro: float                                             # rad, só da ligação
    sj: float                                               # kN·m/rad
    sj_ini: float                                           # no primeiro passo, antes de escoar
    rigida: float                                           # Sj1 e Sj3, os limites
    rotulada: float
    curva: list[tuple[float, float]] = field(default_factory=list)       # (giro, momento)

    medida: bool = True                                     # falso: o giro sai contrário ao momento, além do resíduo

    @property
    def classe(self) -> str:
        """Rotulada pela rigidez inicial; rígida só se a do momento do caso também passar do limite."""
        if not self.medida:
            return NAO_MEDIDA
        return RIGIDA if min(self.sj, self.sj_ini) >= self.rigida else ROTULADA if self.sj_ini <= self.rotulada else SEMIRRIGIDA


def _na_face(a: np.ndarray, b: np.ndarray, outras) -> tuple[np.ndarray, np.ndarray]:
    """As pontas, recuadas meia espessura da parede que passa de lado a lado por elas, inteira ou em dois pedaços."""
    pontas, u = [a, b], (b - a) / np.linalg.norm(b - a)
    for k, sinal in ((0, 1.0), (1, -1.0)):
        saem = []                                                       # (direção, espessura) de cada parede que sai da ponta
        for c, d, t in outras:
            L = np.linalg.norm(d - c)
            v = (d - c) / L
            s = float((pontas[k] - c) @ v)
            if -1e-6 < s < L + 1e-6 and np.linalg.norm(pontas[k] - c - s * v) < 1e-6:
                saem += [(v, t)] * int(s < L - 1e-6) + [(-v, t)] * int(s > 1e-6)
        for n, (v, t) in enumerate(saem):
            seno = np.linalg.norm(np.cross(u, v))
            if seno > 0.1 and any(v @ w < -0.999 for w, _ in saem[n + 1:]):
                pontas[k] = pontas[k] + sinal * u * t / 2 / seno
                break
    return pontas[0], pontas[1]


def secao_do_corte(paredes: list[tuple[np.ndarray, np.ndarray, float]], origem: np.ndarray, eixos: np.ndarray) -> Secao:
    """`paredes`: (ponta, ponta, espessura) no plano do corte. Cada uma é um retângulo de linha média reta. A que chega no meio de outra, como
    a alma na mesa, para na face dela."""
    paredes = [(*_na_face(a, b, [q for q in paredes if q[0] is not a or q[1] is not b]), t) for a, b, t in paredes]
    p = np.array([[(a - origem) @ eixos[1:].T, (b - origem) @ eixos[1:].T] for a, b, _ in paredes])
    t = np.array([x[2] for x in paredes])
    d = p[:, 1] - p[:, 0]
    comp = np.linalg.norm(d, axis=1)
    meio, area, u = p.mean(axis=1), comp * t, d / comp[:, None]
    n = np.column_stack([-u[:, 1], u[:, 0]])
    proprio = area[:, None] * (comp[:, None] ** 2 * u ** 2 + t[:, None] ** 2 * n ** 2) / 12               # em y² e z²
    cg = area @ meio / area.sum()
    iz, iy = (proprio + area[:, None] * (meio - cg) ** 2).sum(axis=0)
    iyz = float((area * (comp ** 2 * u[:, 0] * u[:, 1] + t ** 2 * n[:, 0] * n[:, 1]) / 12 + area * (meio - cg).prod(axis=1)).sum())
    q = np.abs(p - cg).max(axis=(0, 1))
    return Secao(float(area.sum()), float(iy), float(iz), float((comp * t ** 3).sum() / 3), *(float((area * np.abs(u[:, k])).sum()) for k in (0, 1)),
                 float(iy / q[1]), float(iz / q[0]), iyz)


def _balanco(s: Secao, L: float, e: float) -> np.ndarray:
    """(6, 6): deslocamentos da ponta livre por (N, Vy, Vz, Mx, My, Mz) nela, na barra engastada em x = 0 e livre em x = L; `e` em kN/m²."""
    g, f = e / (2 * (1 + NU)), np.zeros((6, 6))
    f[0, 0], f[3, 3] = L / (e * s.a), L / (g * s.j)
    for v, m, i, av, sinal in ((1, 5, s.iz, s.avy, 1), (2, 4, s.iy, s.avz, -1)):
        f[v, v] = L ** 3 / (3 * e * i) + L / (g * av if av > 0 else np.inf)
        f[m, m] = L / (e * i)
        f[v, m] = f[m, v] = sinal * L ** 2 / (2 * e * i)
    return f


def giro_das_barras(barra: Secao, eixos: np.ndarray, no: np.ndarray, corte: np.ndarray, esforcos: np.ndarray, portantes, e: float,
                    outras=()) -> np.ndarray:
    """(3,) nos eixos da barra: o giro no corte dela com as barras ligadas por um nó rígido em `no`. `esforcos` (6,) atuam no corte. `portantes`: (seção,
    eixos, ponta presa) de cada barra que segura o nó; sem nenhuma, o nó é fixo. `outras`: (eixos, corte, esforços) das demais barras carregadas,
    que também giram o nó (D-3236)."""
    r = np.asarray(eixos, float)
    f, m = esforcos[:3] @ r, esforcos[3:] @ r
    fora = corte - no
    giro = (_balanco(barra, float(np.linalg.norm(fora)), e) @ esforcos)[3:]
    k = np.zeros((6, 6))
    for s, ex, ponta in portantes:
        # a barra portante é um balanço da ponta presa ao nó: o x dela vai da ponta para o nó
        q = np.array([-ex[0], -ex[1], ex[2]])
        T = np.zeros((6, 6))
        T[:3, :3] = T[3:, 3:] = q
        L = float(np.linalg.norm(no - ponta))
        b = _balanco(s, L, e)
        b[3, 3] *= SEM_TORCAO                                             # a torção dela não se desconta: fica no giro da ligação (D-3230)
        k += T.T @ np.linalg.inv(b) @ T
    if len(portantes):
        no_no = np.concatenate([f, m + np.cross(fora, f)])
        for ex, c, x in outras:
            f2, m2 = x[:3] @ ex, x[3:] @ ex
            no_no += np.concatenate([f2, m2 + np.cross(c - no, f2)])
        giro = giro + r @ np.linalg.solve(k, no_no)[3:]
    return giro


def giro_do_corte(nos: np.ndarray, u: np.ndarray, origem: np.ndarray, eixos: np.ndarray) -> np.ndarray:
    """(3,) nos eixos da barra: o giro do plano que melhor passa pelos deslocamentos dos nós do corte; o de torção não se calcula."""
    y = (nos - origem) @ eixos.T
    c = np.linalg.lstsq(np.column_stack([np.ones(len(y)), y[:, 2], -y[:, 1]]), u[:, :3] @ eixos[0], rcond=None)[0]
    return np.array([0.0, c[1], c[2]])
