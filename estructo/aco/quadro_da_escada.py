"""AS.5i: a escada metálica como quadro no espaço, para a força no corrimão (D-3723). Sem Qt.

As longarinas são barras de parede fina, com o empenamento (sete graus de liberdade por nó, teoria de Vlasov); os degraus e as travessas, barras presas a
elas por molas ao giro, no ponto da alma em que encostam. Conferido por `tools/bench/cascas_do_corrimao.py`. Unidades: kN e m."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.aco.barras import E, G

E_KN, G_KN = E * 1000.0, G * 1000.0
GL = 7                                                       # u, v, w, θx, θy, θz globais e o empenamento φ′


def _hermite(ei: float, c: float) -> np.ndarray:
    """Barra à flexão, (w, w′) em cada ponta."""
    return ei / c ** 3 * np.array([[12, 6 * c, -12, 6 * c], [6 * c, 4 * c * c, -6 * c, 2 * c * c], [-12, -6 * c, 12, -6 * c], [6 * c, 2 * c * c, -6 * c, 4 * c * c]])


def _saint_venant(gj: float, c: float) -> np.ndarray:
    return gj / 30 / c * np.array([[36, 3 * c, -36, 3 * c], [3 * c, 4 * c * c, -3 * c, -c * c], [-36, -3 * c, 36, -3 * c], [3 * c, -c * c, -3 * c, 4 * c * c]])


def _cruz(r) -> np.ndarray:
    x, y, z = r
    return np.array([[0.0, z, -y], [-z, 0.0, x], [y, -x, 0.0]])          # θ → θ × r


@dataclass(frozen=True)
class Perfil:
    """`forte` e `fraca`: inércias (m⁴); `corte`: do centroide ao centro de cisalhamento, no rumo y da barra."""
    area: float
    forte: float
    fraca: float
    j: float
    cw: float
    corte: float = 0.0


@dataclass
class Trecho:
    """Barra de parede fina entre os nós `a` e `b`; `eixos`: x ao longo, y de través e z na altura da alma."""
    a: int
    b: int
    perfil: Perfil
    eixos: np.ndarray
    comprimento: float

    def rigidez(self) -> np.ndarray:
        p, c, k = self.perfil, self.comprimento, np.zeros((14, 14))
        def por(gl, m, sinais):
            s = np.array(sinais, float)
            k[np.ix_(gl, gl)] += m * np.outer(s, s)
        por((0, 7), E_KN * p.area / c * np.array([[1, -1], [-1, 1]]), (1, 1))
        por((1, 5, 8, 12), _hermite(E_KN * p.fraca, c), (1, 1, 1, 1))              # v′ = θz
        por((2, 4, 9, 11), _hermite(E_KN * p.forte, c), (1, -1, 1, -1))            # w′ = −θy
        por((3, 6, 10, 13), _hermite(E_KN * p.cw, c) + _saint_venant(G_KN * p.j, c), (1, 1, 1, 1))
        return k

    def ao_local(self) -> np.ndarray:
        """Graus globais do centroide → locais, com o deslocamento de través no centro de cisalhamento."""
        t = np.zeros((14, 14))
        for n in (0, 7):
            t[n:n + 3, n:n + 3] = t[n + 3:n + 6, n + 3:n + 6] = self.eixos
            t[n + 6, n + 6] = 1.0
        s = np.eye(14)
        s[2, 3] = s[9, 10] = self.perfil.corte
        return s @ t


@dataclass
class Travessa:
    """Barra entre as duas longarinas: `braco_*`, do centroide do nó à ponta dela; `mola` = (giro em torno do rumo da escada, em torno da vertical),
    kN·m/rad, infinitas quando soldada. `forte`: inércia na vertical."""
    a: int
    b: int
    braco_a: np.ndarray
    braco_b: np.ndarray
    area: float
    forte: float
    fraca: float
    mola: tuple[float, float]
    eixos: np.ndarray
    vao: float

    def rigidez(self) -> np.ndarray:
        """12 × 12 nas pontas de fora das molas, em eixos locais (x de uma longarina à outra, y no rumo da escada, z para cima)."""
        c = self.vao
        k = np.zeros((12, 12))
        for gl, m, s in (((0, 6), E_KN * self.area / c * np.array([[1, -1], [-1, 1]]), (1, 1)), ((1, 5, 7, 11), _hermite(E_KN * self.fraca, c), (1, 1, 1, 1)),
                         ((2, 4, 8, 10), _hermite(E_KN * self.forte, c), (1, -1, 1, -1))):
            k[np.ix_(gl, gl)] += m * np.outer(s, s)
        # as molas em série: gl 4 e 10 (em torno do rumo da escada), 5 e 11 (da vertical)
        gl = [4, 5, 10, 11]
        f = np.diag([0.0 if np.isinf(m) else 1.0 / m for m in self.mola * 2])
        so = np.zeros((12, 4))
        so[gl, range(4)] = 1.0
        meio = np.linalg.solve(np.eye(4) + f @ k[np.ix_(gl, gl)], f)
        return k - k @ so @ meio @ so.T @ k

    def ao_local(self) -> np.ndarray:
        """14 globais dos dois nós → 12 locais nas pontas."""
        t = np.zeros((12, 2 * GL))
        for n, m, r in ((0, 0, self.braco_a), (6, GL, self.braco_b)):
            t[n:n + 3, m:m + 3] = self.eixos
            t[n:n + 3, m + 3:m + 6] = self.eixos @ _cruz(r)
            t[n + 3:n + 6, m + 3:m + 6] = self.eixos
        return t


@dataclass
class Quadro:
    nos: list[np.ndarray] = field(default_factory=list)
    trechos: list[Trecho] = field(default_factory=list)
    travessas: list[Travessa] = field(default_factory=list)
    presos: set[int] = field(default_factory=set)

    def no(self, p) -> int:
        self.nos.append(np.asarray(p, float))
        return len(self.nos) - 1

    def prender(self, no: int, *quais: int) -> None:
        self.presos |= {GL * no + q for q in quais}

    def resolver(self, cargas: list[tuple[int, np.ndarray, np.ndarray]]) -> "Resposta":
        """`cargas`: (nó, força em kN, braço do centroide ao ponto dela em m)."""
        n = GL * len(self.nos)
        k, f = np.zeros((n, n)), np.zeros(n)
        feitas = []
        for x in (*self.trechos, *self.travessas):
            gl = [GL * q + i for q in (x.a, x.b) for i in range(GL)]
            t = x.ao_local()
            ke = x.rigidez() @ t
            k[np.ix_(gl, gl)] += t.T @ ke
            feitas.append((gl, ke))
        for no, forca, braco in cargas:
            f[GL * no:GL * no + 3] += forca
            f[GL * no + 3:GL * no + 6] += np.cross(braco, forca)
        livres = np.setdiff1d(np.arange(n), sorted(self.presos))
        u = np.zeros(n)
        u[livres] = np.linalg.solve(k[np.ix_(livres, livres)], f[livres])
        forcas = [ke @ u[gl] for gl, ke in feitas]
        m = len(self.trechos)
        return Resposta(u.reshape(-1, GL), np.array(forcas[:m]).reshape(-1, 2, GL), np.array(forcas[m:]).reshape(-1, 2, 6), (k @ u - f).reshape(-1, GL))


@dataclass(frozen=True)
class Resposta:
    u: np.ndarray                                            # nó × (u, v, w, θx, θy, θz, φ′)
    trechos: np.ndarray                                      # trecho × ponta × (N, Vy, Vz, T, My, Mz, B), forças do nó sobre a barra
    travessas: np.ndarray                                    # travessa × ponta × (N, Vy, Vz, T, My, Mz)
    reacoes: np.ndarray


# ------------------------------------------------------------------------------------------------ tensões
def cantos(s, lado: float) -> list[tuple[float, float, float]]:
    """(y, z, ω) dos pontos da linha média das mesas e dos enrijecedores, do centroide, com ω em relação ao centro de cisalhamento e zero no meio da
    alma. `lado`: o rumo y para onde as mesas do U abrem."""
    ho, saida = s.h - s.tf, []
    if s.forma == "I":
        return [(y * s.b / 2, z * ho / 2, y * s.b / 2 * z * ho / 2) for y in (-1.0, 1.0) for z in (-1.0, 1.0)]
    alma, corte = -(s.xg - s.tw / 2), s.x0                   # com as mesas para +y: o meio da alma e o centro de cisalhamento
    for z in (-ho / 2, ho / 2):
        w = -(alma - corte) * z
        saida.append((lado * alma, z, lado * w))
        ponta = s.b - s.xg - (s.tw / 2 if s.enrijecedor else 0.0)
        w += z * (ponta - alma)
        saida.append((lado * ponta, z, lado * w))
        if s.enrijecedor:
            dz = -math.copysign(s.enrijecedor - s.tw / 2, z)
            saida.append((lado * ponta, z + dz, lado * (w - (ponta - corte) * dz)))
    return saida


def tensao(s, lado: float, forcas: np.ndarray) -> np.ndarray:
    """MPa: a maior tensão normal em cada ponta de cada trecho; `forcas`: trecho × ponta × (N, Vy, Vz, T, My, Mz, B)."""
    n, my, mz, b = (forcas[..., k] * np.array([-1.0, 1.0]) for k in (0, 4, 5, 6))
    return np.max([np.abs(n / s.area + my * z / s.ix - mz * y / s.iy + b * w / s.cw) for y, z, w in cantos(s, lado)], axis=0) / 1000.0
