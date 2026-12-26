"""MET.7: flambagem elástica de seções de parede fina pelo método das faixas finitas, e as forças e momentos críticos local e
distorcional que a NBR 14762:2010 pede (9.2, 9.7, 9.8 e Anexo C). mm, N e MPa. Sem Qt.

Faixa com uma meia-onda senoidal entre apoios simples: membrana linear na largura e placa fina cúbica (Cheung, Finite Strip Method in
Structural Analysis, 1976; Schafer e Ádány, 18th Int. Spec. Conf. on Cold-Formed Steel Structures, 2006). Numa meia-onda de
comprimento a, com k = π/a, a rigidez é K = K0 + k·K1 + k²·K2 + k⁴·K4 e a geométrica, k²·G: as cinco matrizes montam-se uma vez e a
curva inteira sai delas.

Quando a curva não tem um mínimo claro, ou o mínimo já é do modo global, o comprimento crítico vem dos modos puros local e distorcional da seção de cantos vivos, com as
restrições mecânicas da faixa finita restrita (Ádány e Schafer, Thin-Walled Structures 46, 2008), e o fator é calculado nesse
comprimento com os raios de dobra (Li e Schafer, 20th Int. Spec. Conf. on Cold-Formed Steel Structures, 2010), lido na curva e
limitado por baixo a 90 % do fator sem as formas globais, que na seção pequena mandam já nesse comprimento. Sem mínimo nem
no modo puro (cantoneira), o fator é o do modo puro na maior meia-onda. Vale para seção aberta sem ramificação.

Cada nó tem quatro graus de liberdade: X e Y no plano da seção, V ao longo da barra e o giro. Tensão de compressão é positiva.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.linalg import eigh, null_space
from scipy.optimize import minimize_scalar

from estructo.aco.materiais import NI, E
from estructo.aco.perfis_dobrados import LinhaMedia

LOCAL, DISTORCIONAL = "local", "distorcional"
MINIMO, MODO_PURO = "mínimo da curva", "comprimento do modo puro"
SEM_MINIMO = "limite do modo puro"                 # a face em balanço da cantoneira: o fator só cai com o comprimento
_PROXIMO = 1.6                                     # razão entre o mínimo da curva e o comprimento do modo puro para serem o mesmo modo
_INTERACAO = 0.9                                   # o modo global tira no máximo 10 % do fator local ou distorcional (D-3060)
_OUTRO_MODO = 0.4                                  # abaixo desta fração do modo puro, o que se lê ali é outro modo (D-3060)


@dataclass(frozen=True)
class Tensao:
    """Tensão de referência σ = a + bx·x + by·y nas coordenadas da linha média (MPa, compressão positiva)."""
    a: float
    bx: float = 0.0
    by: float = 0.0

    def nos(self, xy: np.ndarray) -> np.ndarray:
        return self.a + self.bx * xy[:, 0] + self.by * xy[:, 1]


@dataclass(frozen=True)
class Critico:
    """`fator` multiplica a tensão de referência; `meia_onda` em mm; `origem`: MINIMO, MODO_PURO ou SEM_MINIMO."""
    fator: float
    meia_onda: float
    origem: str


@dataclass(frozen=True)
class Criticos:
    """Flambagem elástica da seção. None: a seção não tem o modo (U sem enrijecedor não tem distorcional) ou nada é comprimido."""
    local: Critico | None
    distorcional: Critico | None


def _faixas(largura, t, s1, s2, e, ni):
    """K0, K1, K2, K4 e G de cada faixa nos eixos dela: (u1, v1, u2, v2, w1, θ1, w2, θ2), n × 8 × 8, sem o fator a/2."""
    xi, peso = np.polynomial.legendre.leggauss(4)                        # exato até o grau 7 (tensão linear × w²)
    xi, peso = (xi + 1) / 2, peso / 2
    n = len(largura)
    k0, k1, k2, k4, kg = (np.zeros((n, 8, 8)) for _ in range(5))
    b = largura
    em, g = e / (1 - ni ** 2) * t, e / (2 * (1 + ni)) * t
    d = e * t ** 3 / 12 / (1 - ni ** 2)

    def soma(m, c, p, q):
        m += c[:, None, None] * p[:, :, None] * q[:, None, :]

    for x, p in zip(xi, peso):
        ds = p * b
        u, ul, v, vl, w, wl, wll = (np.zeros((n, 8)) for _ in range(7))
        u[:, 0], u[:, 2] = 1 - x, x
        v[:, 1], v[:, 3] = 1 - x, x
        ul[:, 0], ul[:, 2] = -1 / b, 1 / b
        vl[:, 1], vl[:, 3] = -1 / b, 1 / b
        w[:, 4], w[:, 5], w[:, 6], w[:, 7] = 1 - 3 * x**2 + 2 * x**3, b * (x - 2 * x**2 + x**3), 3 * x**2 - 2 * x**3, b * (x**3 - x**2)
        wl[:, 4], wl[:, 5], wl[:, 6], wl[:, 7] = (6 * x**2 - 6 * x) / b, 1 - 4 * x + 3 * x**2, (6 * x - 6 * x**2) / b, 3 * x**2 - 2 * x
        wll[:, 4], wll[:, 5] = (12 * x - 6) / b**2, (6 * x - 4) / b
        wll[:, 6], wll[:, 7] = (6 - 12 * x) / b**2, (6 * x - 2) / b
        # εs = u', εz = −k·v, γ = k·u + v'
        soma(k0, em * ds, ul, ul)
        soma(k0, g * ds, vl, vl)
        for p1, p2 in ((ul, v), (v, ul)):
            soma(k1, -ni * em * ds, p1, p2)
        for p1, p2 in ((u, vl), (vl, u)):
            soma(k1, g * ds, p1, p2)
        soma(k2, em * ds, v, v)
        soma(k2, g * ds, u, u)
        # curvaturas w'', −k²·w e torção k·w'
        soma(k0, d * ds, wll, wll)
        for p1, p2 in ((wll, w), (w, wll)):
            soma(k2, -ni * d * ds, p1, p2)
        soma(k2, 2 * (1 - ni) * d * ds, wl, wl)
        soma(k4, d * ds, w, w)
        s = (s1 * (1 - x) + s2 * x) * t * ds
        for f in (u, v, w):
            soma(kg, s, f, f)
    return k0, k1, k2, k4, kg


def _globais(xy: np.ndarray, ij: np.ndarray) -> np.ndarray:
    """Deslocamento longitudinal dos quatro modos globais nos nós: constante, x, y e a coordenada setorial."""
    setorial = np.zeros(len(xy))
    for i, j in ij:
        setorial[j] = setorial[i] + xy[i, 0] * xy[j, 1] - xy[j, 0] * xy[i, 1]
    g = np.column_stack([np.ones(len(xy)), xy, setorial])
    return g / np.abs(g).max(axis=0).clip(1e-12)


class Secao:
    """Seção em faixas sob uma tensão de referência. `fixos`: pares (nó, grau de liberdade 0 a 3) impedidos em todo o comprimento."""

    def __init__(self, nos, paredes, tensao: Tensao, fixos=(), e: float = E, ni: float = NI):
        self.xy = np.asarray(nos, float)
        ij = np.array([(i, j) for i, j, _ in paredes], int)
        self.ij, self.t = ij, np.array([t for *_, t in paredes], float)
        delta = self.xy[ij[:, 1]] - self.xy[ij[:, 0]]
        self.larguras = np.hypot(*delta.T)
        if self.larguras.min() <= 0 or self.t.min() <= 0:
            raise ValueError("parede de largura ou espessura nula")
        s = tensao.nos(self.xy)
        self.comprimida = bool(s.max() > 1e-9 * np.abs(s).max())
        c, sn = (delta / self.larguras[:, None]).T
        r = np.zeros((len(ij), 8, 8))                                    # u = R·(X1, Y1, V1, θ1, X2, Y2, V2, θ2)
        for local, no in ((0, 0), (2, 4)):
            r[:, local, no], r[:, local, no + 1] = c, sn
            r[:, local + 1, no + 2] = 1
            r[:, local + 4, no], r[:, local + 4, no + 1] = -sn, c
            r[:, local + 5, no + 3] = 1
        gdl = np.concatenate([4 * ij[:, :1] + np.arange(4), 4 * ij[:, 1:] + np.arange(4)], axis=1)
        n = 4 * len(self.xy)
        self.matrizes = []
        for m in _faixas(self.larguras, self.t, s[ij[:, 0]], s[ij[:, 1]], e, ni):
            global_ = np.zeros((n, n))
            np.add.at(global_, (gdl[:, :, None], gdl[:, None, :]), r.transpose(0, 2, 1) @ m @ r)
            self.matrizes.append(global_)
        presos = {4 * i + g for i, g in fixos}
        self.livres = np.array([i for i in range(n) if i not in presos])

    def massa(self) -> np.ndarray:
        """∫ t·Ni·Nj ds do deslocamento longitudinal linear nas paredes."""
        m = np.zeros((len(self.xy),) * 2)
        for (i, j), c, t in zip(self.ij, self.larguras, self.t):
            m[np.ix_((i, j), (i, j))] += c * t / 6 * np.array([[2, 1], [1, 2]])
        return m

    def base_sem_globais(self) -> np.ndarray:
        """Formas com deslocamento longitudinal ortogonal ao da barra inteira que se encurta, curva ou torce: sobram a flambagem
        local e a distorcional. Paredes em sequência, sem ramificação."""
        restricoes = np.zeros((4, 4 * len(self.xy)))
        restricoes[:, 2::4] = _globais(self.xy, self.ij).T @ self.massa()
        restricoes /= np.abs(restricoes).max(axis=1, keepdims=True).clip(1e-300)
        return null_space(restricoes, rcond=1e-9)

    def _rigidez(self, meia_onda: float) -> tuple[np.ndarray, np.ndarray]:
        k = math.pi / meia_onda
        k0, k1, k2, k4, kg = self.matrizes
        return k0 + k * k1 + k ** 2 * k2 + k ** 4 * k4, k ** 2 * kg

    def modo(self, meia_onda: float, base: np.ndarray | None = None) -> tuple[float, np.ndarray]:
        """(menor fator positivo, deslocamentos nó × 4 com máximo 1) na meia-onda, só com as formas das colunas de `base` se dada."""
        k, g = self._rigidez(meia_onda)
        if base is None:
            base = np.eye(len(k))[:, self.livres]
        k, g = base.T @ k @ base, base.T @ g @ base
        escala = 1 / np.sqrt(np.diag(k))                                 # rigidez de membrana e de placa têm ordens muito diferentes
        k, g = k * escala[:, None] * escala, g * escala[:, None] * escala
        n = len(k)
        mu, q = eigh(g, k, subset_by_index=[n - 1, n - 1])
        if mu[0] <= 1e-14:
            return math.inf, np.zeros((len(self.xy), 4))
        d = (base @ (escala * q[:, 0])).reshape(-1, 4)
        return 1 / float(mu[0]), d / np.abs(d[:, :3]).max()

    def fator(self, meia_onda: float) -> float:
        """Menor multiplicador da tensão de referência que flamba a seção em meias-ondas deste comprimento."""
        k, g = self._rigidez(meia_onda)
        i = np.ix_(self.livres, self.livres)
        mu = eigh(g[i], k[i], subset_by_index=[len(self.livres) - 1] * 2, eigvals_only=True)[0]
        return 1 / float(mu) if mu > 1e-14 else math.inf

    def curva(self, comprimentos) -> np.ndarray:
        """Curva de flambagem: o menor fator em cada meia-onda."""
        return np.array([self.fator(a) for a in comprimentos])


def _minimos(f, comprimentos) -> list[tuple[float, float]]:
    """(comprimento, valor) dos mínimos de `f` no interior do intervalo, refinados."""
    y = np.array([f(a) for a in comprimentos])
    saida = []
    for i in range(1, len(y) - 1):
        if np.isfinite(y[i]) and y[i] < y[i - 1] and y[i] <= y[i + 1]:
            r = minimize_scalar(lambda z: f(math.exp(z)), bounds=(math.log(comprimentos[i - 1]), math.log(comprimentos[i + 1])),
                                method="bounded", options={"xatol": 1e-4})
            a, v = (math.exp(r.x), float(r.fun)) if r.fun <= y[i] else (comprimentos[i], y[i])
            saida.append((float(a), float(v)))
    return saida


class ModosPuros:
    """Formas puras da seção de cantos vivos, com a malha de `LinhaMedia.cantos_vivos`.

    Local: os cantos não saem do lugar e nada se desloca ao longo da barra. Distorcional: as faces não esticam na largura nem distorcem
    no plano delas (o deslocamento longitudinal dos cantos define tudo) e o deslocamento longitudinal é ortogonal ao dos quatro modos
    globais: alongamento, duas flexões e torção."""

    def __init__(self, viva: LinhaMedia, tensao: Tensao):
        self.secao = s = Secao(viva.nos, viva.paredes, tensao)
        xy, n = s.xy, len(s.xy)
        cantos = [int(np.argmin(np.hypot(*(xy - v).T))) for v in np.array(viva.vertices)]
        faces = list(zip(cantos, cantos[1:]))
        tg = [(xy[j] - xy[i]) / np.hypot(*(xy[j] - xy[i])) for i, j in faces]
        meio = cantos[1:-1]
        # colunas: deslocamento normal à face dos nós que não são cantos internos, e os giros
        soltas = []
        for (i, j), d in zip(faces, tg):
            for no in range(i, j + 1):
                if no not in meio:
                    c = np.zeros(4 * n)
                    c[4 * no], c[4 * no + 1] = -d[1], d[0]
                    soltas.append(c)
        self.base_local = np.column_stack(soltas + [np.eye(4 * n)[4 * no + 3] for no in range(n)])
        # V unitário em cada canto → V linear nas faces, u = −V'/k em cada face, cantos nas duas faces e o resto por equilíbrio na largura
        v = np.zeros((n, len(cantos)))
        plano = np.zeros((4 * n, len(cantos)))                           # deslocamentos no plano × k
        for m in range(len(cantos)):
            u = []
            for f, (i, j) in enumerate(faces):
                largura = np.hypot(*(xy[j] - xy[i]))
                va, vb = float(m == f), float(m == f + 1)
                for no in range(i, j + 1):
                    v[no, m] = va + (vb - va) * np.hypot(*(xy[no] - xy[i])) / largura
                u.append(-(vb - va) / largura)
                for no in range(i, j + 1):
                    if no not in meio:
                        plano[4 * no:4 * no + 2, m] = u[f] * tg[f]
            for f, no in enumerate(meio):
                plano[4 * no:4 * no + 2, m] = np.linalg.solve(np.array([tg[f], tg[f + 1]]), [u[f], u[f + 1]])
        k0, b = s.matrizes[0], self.base_local
        self._plano = plano - b @ np.linalg.solve(b.T @ k0 @ b, b.T @ k0 @ plano) if len(meio) > 1 else plano
        q = null_space(_globais(xy, s.ij).T @ s.massa() @ v, rcond=1e-9)
        self._v, self._plano = v @ q, self._plano @ q
        self.tem_distorcional = len(meio) > 1 and q.shape[1] > 0

    def base_distorcional(self, meia_onda: float) -> np.ndarray:
        b = self._plano * meia_onda / math.pi
        b[2::4] += self._v
        return b

    def fator(self, qual: str, meia_onda: float) -> float:
        base = self.base_local if qual == LOCAL else self.base_distorcional(meia_onda)
        return self.secao.modo(meia_onda, base)[0]


def comprimentos(linha: LinhaMedia, n: int = 50) -> np.ndarray:
    """Meias-ondas da curva, em progressão geométrica: de 1/10 a 40 vezes a maior face."""
    maior = max(math.dist(a, b) for a, b in zip(linha.vertices, linha.vertices[1:]))
    return np.geomspace(maior / 10, 40 * maior, n)


def criticos(linha: LinhaMedia, tensao: Tensao) -> Criticos:
    """Flambagem local e distorcional da seção sob a tensão de referência (D-3060)."""
    secao = Secao(linha.nos, linha.paredes, tensao)
    if not secao.comprimida:
        return Criticos(None, None)
    puros = ModosPuros(linha.cantos_vivos(), tensao)
    meias = comprimentos(linha)
    da_curva = _minimos(secao.fator, meias)
    base = secao.base_sem_globais()

    def sem_globais(a):
        return secao.modo(a, base)[0]

    def achar(qual):
        m = _minimos(lambda a: puros.fator(qual, a), meias)
        if not m:
            f = puros.fator(qual, meias[-1])
            return Critico(f, float(meias[-1]), SEM_MINIMO) if math.isfinite(f) else None
        a, puro = min(m, key=lambda p: p[1])
        perto = [p for p in da_curva if 1 / _PROXIMO < p[0] / a < _PROXIMO]
        if perto:
            onda, f = min(perto, key=lambda p: abs(math.log(p[0] / a)))
            if f >= _INTERACAO * sem_globais(onda):                      # senão o mínimo da curva já é do modo global
                return Critico(f, onda, MINIMO) if f >= _OUTRO_MODO * puros.fator(qual, onda) else None
        f = max(secao.fator(a), _INTERACAO * sem_globais(a))
        return Critico(f, a, MODO_PURO) if f >= _OUTRO_MODO * puro else None

    return Criticos(achar(LOCAL), achar(DISTORCIONAL) if puros.tem_distorcional else None)
