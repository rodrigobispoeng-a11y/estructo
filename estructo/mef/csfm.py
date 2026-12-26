"""MF.5: concreto armado no plano pelos campos de tensão compatíveis (CSFM), na malha da calculadora. Sem Qt.

O método, as leis dos materiais e a solução são os da calculadora de blocos (`fundacoes.blocos.csfm`: Kaufmann, Mata-Falcón
et al., *Compatible Stress Field Design of Structural Concrete*, ETH Zurich e IDEA StatiCa, 2020, cap. 3; decisões D-707 a
D-713). Aqui entram a malha qualquer de quadriláteros, as armaduras cruzando os elementos em qualquer direção, a taxa efetiva de
cada linha de barras pela geometria (Fig. 3.3) e a leitura do modelo da calculadora.

Área de material sem fck (aço) é placa elástica. Todas as cargas da combinação crescem juntas; a carga última é o maior
múltiplo dela em equilíbrio, com os critérios de parada do livro (3.6.7).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from estructo.fundacoes.blocos import csfm as cs
from estructo.mef import analise as an
from estructo.mef import malha as mm
from estructo.mef.modelo import PLANO, Armadura, Modelo, ModeloInvalido

MAXIMO = "a carga chegou ao máximo e não cresce mais"
DIVERGIU = "a solução deixou de convergir antes do máximo"
_CANTOS = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)], float)


def _derivadas(p: np.ndarray, xi: float, et: float) -> tuple[np.ndarray, float]:
    """(∂N/∂x e ∂N/∂y (2 × 4), det J) do quadrilátero bilinear de cantos `p` (4 × 2)."""
    d = np.array(cs._dN(xi, et))
    J = d @ p
    return np.linalg.solve(J, d), float(np.linalg.det(J))


def _naturais(p: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Coordenadas (ξ, η) do ponto `x` no quadrilátero (Newton na interpolação bilinear)."""
    c = np.zeros(2)
    for _ in range(20):
        N = (1 + c[0] * _CANTOS[:, 0]) * (1 + c[1] * _CANTOS[:, 1]) / 4
        r = x - N @ p
        if np.abs(r).max() < 1e-12:
            break
        c += np.linalg.solve((np.array(cs._dN(*c)) @ p).T, r)
    return c


def linhas(a: Armadura) -> list[tuple[np.ndarray, np.ndarray]]:
    """As retas da armadura no plano (x, z), com as repetições."""
    p, q, d = (np.array((v[0], v[2]), float) for v in (a.p, a.q, a.passo))
    return [(p + k * d, q + k * d) for k in range(a.vezes + 1)]


@dataclass(frozen=True)
class BarraMEF(cs.Barra):
    dono: int = 0                                 # id da armadura


@dataclass
class MalhaPlana:
    """O que `cs.calcular` pede de um modelo 2D, sobre quadriláteros quaisquer."""
    nos: np.ndarray                               # (n, 2): x e z
    quads: np.ndarray
    t: np.ndarray                                 # (m,) espessura, m
    placa: np.ndarray                             # (m,) bool
    concreto: cs.Concreto
    aco: cs.Aco
    E_placa: float
    barras: list
    fixos: dict[int, float]
    cargas: np.ndarray
    molas: np.ndarray
    arrancamento: bool = True                     # barras de taxa abaixo da crítica pela eq. 3.6; senão, sem o concreto
    ndim: int = 2
    segmentos: list = field(default_factory=list)      # (barra, p0, p1) de cada trecho, na ordem dos segmentos

    @property
    def n_nos(self) -> int:
        return len(self.nos)

    @property
    def rho_critica(self) -> float:
        """Taxa que distribui as fissuras (eq. 3.5)."""
        return cs.rho_cr(self.concreto.fct, self.aco.fyd, self.aco.Es / self.concreto.E)

    def montar(self):
        elems = []
        P = self.nos[self.quads]
        for k, q in enumerate(self.quads):
            Bs, w = [], []
            for xi in cs._G:
                for et in cs._G:
                    d, det = _derivadas(P[k], xi, et)
                    B = np.zeros((3, 8))
                    B[0, 0::2], B[1, 1::2] = d
                    B[2, 0::2], B[2, 1::2] = d[1], d[0]
                    Bs.append(B)
                    w.append(det * self.t[k])
            elems.append(cs._Elem(np.column_stack([2 * q, 2 * q + 1]).ravel(), Bs, w, bool(self.placa[k])))
        self.segmentos = []
        segs = [s for b in self.barras for s in self._segmentos(b, P)]
        return elems, segs

    def _segmentos(self, b, P):
        p0, p1 = np.array(b.p0), np.array(b.p1)
        L = float(np.linalg.norm(p1 - p0))
        e = (p1 - p0) / L
        n = np.array([-e[1], e[0]])
        # cortes: cruzamento da reta com os lados dos elementos; nó em cima da reta conta como cruzamento
        dn, ds = (P - p0) @ n, (P - p0) @ e
        perto = np.flatnonzero((dn.min(axis=1) <= 1e-9) & (dn.max(axis=1) >= -1e-9) & (ds.max(axis=1) > 0)
                               & (ds.min(axis=1) < L))
        d1, s1 = dn[perto], ds[perto]
        d2, s2 = np.roll(d1, -1, axis=1), np.roll(s1, -1, axis=1)
        cruza = d1 * d2 < 0
        with np.errstate(divide="ignore", invalid="ignore"):
            s = np.where(cruza, s1 + (s2 - s1) * d1 / (d1 - d2), 0.0)[cruza]
        s = np.concatenate([[0.0, L], s, s1[np.abs(d1) <= 1e-9]])
        s = np.unique(np.round(s[(s >= 0) & (s <= L)], 9))
        s = s[np.r_[True, np.diff(s) > 1e-7]]
        saida = []
        for a, c in zip(s[:-1], s[1:]):
            meio = p0 + e * (a + c) / 2
            k = self._elemento(P, perto, meio)
            if k is None:
                raise ModeloInvalido(f"a armadura {b.dono} sai do concreto perto de X = {meio[0]:.2f}, Z = {meio[1]:.2f} m"
                                     .replace(".", ","))
            bs, ws = [], []
            for g in cs._G:
                d, _det = _derivadas(P[k], *_naturais(P[k], p0 + e * ((a + c) / 2 + g * (c - a) / 2)))
                v = np.zeros(8)
                v[0::2], v[1::2] = e[0] * (e @ d), e[1] * (e @ d)
                bs.append(v)
                ws.append((c - a) / 2)
            q = self.quads[k]
            saida.append(cs._Seg(np.column_stack([2 * q, 2 * q + 1]).ravel(), bs, ws, b))
            self.segmentos.append((b, p0 + e * a, p0 + e * c))
        return saida

    def _elemento(self, P, perto, x) -> int | None:
        """O elemento de concreto que contém o ponto (a borda vale)."""
        Q = P[perto]
        lado = np.roll(Q, -1, axis=1) - Q
        r = x - Q
        dentro = (lado[..., 0] * r[..., 1] - lado[..., 1] * r[..., 0] >= -1e-9).all(axis=1) & ~self.placa[perto]
        k = np.flatnonzero(dentro)
        return int(perto[k[0]]) if len(k) else None


# ------------------------------------------------------------------------------------------------ taxa efetiva
def _contorno(quads: np.ndarray, nos: np.ndarray) -> np.ndarray:
    """Lados de um elemento só (contorno do concreto e dos furos): (k, 2, 2)."""
    a, b = quads.ravel(), np.roll(quads, -1, axis=1).ravel()
    chave = np.minimum(a, b).astype(np.int64) * len(nos) + np.maximum(a, b)
    _u, i, n = np.unique(chave, return_index=True, return_counts=True)
    i = i[n == 1]
    return np.stack([nos[a[i]], nos[b[i]]], axis=1)


def _ate_o_contorno(x: np.ndarray, d: np.ndarray, contorno: np.ndarray) -> float:
    """Distância do ponto `x` à face do concreto na direção `d`."""
    a, e = contorno[:, 0] - x, contorno[:, 1] - contorno[:, 0]
    det = d[0] * -e[:, 1] + d[1] * e[:, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        s = (a[:, 0] * -e[:, 1] + a[:, 1] * e[:, 0]) / det
        t = (d[0] * a[:, 1] - d[1] * a[:, 0]) / det
    ok = (np.abs(det) > 1e-12) & (s > 1e-9) & (t >= -1e-9) & (t <= 1 + 1e-9)
    return float(s[ok].min()) if ok.any() else math.inf


def taxas_efetivas(barras: list, espessura: float, contorno: np.ndarray, ft: float, fct: float, ramos: list[int]) -> list[float]:
    """ρef de cada linha de barras (Fig. 3.3, `cs.rho_ef_linhas`), na seção pelo meio dela: contam as paralelas que a normal
    encontra e as faces do concreto."""
    p, q = np.array([b.p0 for b in barras]), np.array([b.p1 for b in barras])
    L = np.linalg.norm(q - p, axis=1)
    e = (q - p) / L[:, None]
    saida = []
    for k, b in enumerate(barras):
        n = np.array([-e[k, 1], e[k, 0]])
        x = (p[k] + q[k]) / 2
        par = np.abs(e @ n) < 0.02
        s0, s1 = (p - x) @ e[k], (q - x) @ e[k]
        par &= (np.minimum(s0, s1) <= 1e-9) & (np.maximum(s0, s1) >= -1e-9)
        cota = (p - x) @ n
        viz = np.flatnonzero(par & (np.abs(cota) < 2.0))
        # barras na mesma cota somam a área (emendas, camadas coincidentes)
        z: list[float] = []
        grupos: list[list[int]] = []
        for i in viz[np.argsort(cota[viz], kind="stable")]:
            if z and cota[i] - z[-1] < 1e-3:
                grupos[-1].append(i)
            else:
                z.append(float(cota[i]))
                grupos.append([i])
        lim = (-_ate_o_contorno(x, -n, contorno), _ate_o_contorno(x, n, contorno))
        dentro = [i for i, c in enumerate(z) if lim[0] < c < lim[1]]
        r = cs.rho_ef_linhas([z[i] for i in dentro], [max(barras[g].phi for g in grupos[i]) for i in dentro],
                             [sum(barras[g].As for g in grupos[i]) for i in dentro], lim, ft, fct, espessura,
                             [sum(ramos[g] for g in grupos[i]) for i in dentro])
        saida.append(next(r[j] for j, i in enumerate(dentro) if k in grupos[i]))
    return saida


# ------------------------------------------------------------------------------------------------ solução
TB1_TB0 = 0.5                                     # aderência depois e antes do escoamento (τb1 = fct, τb0 = 2·fct; livro, 3.3.4)


def eps_m_arrancamento(s: np.ndarray, aco: cs.Aco) -> np.ndarray:
    """εm(σsr) da barra que atravessa uma fissura isolada, com taxa abaixo da crítica (modelo de arrancamento, eq. 3.6): a barra
    escorrega dos dois lados da fissura até onde a aderência a ancora, e a abertura se reparte no comprimento que a ancora na
    ruptura, l = Ø/(2·τb1)·[ft − fy·(1 − τb1/τb0)]. Nem a bitola nem a taxa ficam na expressão."""
    fy, k = aco.fyd, TB1_TB0
    base = aco.ftd - fy * (1 - k)
    d = np.maximum(s - fy, 0.0)
    return (np.minimum(s, fy) ** 2 * k / (2 * aco.Es) + d * fy / aco.Es + d * d / (2 * aco.Esh)) / base


class _Aco:
    """σsr(εm) das barras em tabela: a eq. 3.3 (`cs._eps_m_tcm_vet`) dá εm(σ); os pontos são os cantos da lei e mais alguns
    no ramo curvo, então a interpolação linear é a própria lei nos ramos retos e o módulo tangente sai junto. Nas barras de
    `pom`, a lei do arrancamento; o começo dela é uma reta até a deformação de fissuração, como no enrijecimento (D-708 b)."""
    CURVO = 40

    def __init__(self, phi, rho, tcm, aco: cs.Aco, fct: float, Ec: float, pom=False) -> None:
        self.aco = aco
        lei = np.where(tcm, rho, np.where(pom, -1.0, 0.0))
        chaves, self.grupo = np.unique(np.column_stack([np.where(lei > 0, phi, 0.0), lei]), axis=0, return_inverse=True)
        self.grupo = self.grupo.ravel()
        ey, eu = aco.fyd / aco.Es, aco.fyd / aco.Es + (aco.ftd - aco.fyd) / aco.Esh
        self.tab = []
        for ph, rh in chaves:
            e, s = np.array([0.0, ey, eu]), np.array([0.0, aco.fyd, aco.ftd])
            if rh > 0:
                sr = aco.lam * cs.sr0(ph, fct, rh)
                e_cr = fct / Ec
                s1 = aco.Es * e_cr + 2 * fct * sr / ph
                s2 = min(aco.fyd + 2 * fct * sr / ph, aco.ftd)
                s = np.unique(np.concatenate([[0.0, min(s1, aco.fyd)], np.linspace(aco.fyd, s2, self.CURVO), [aco.ftd]]))
                e = np.maximum.accumulate(cs._eps_m_tcm_vet(s, aco, fct, ph, rh, Ec)) + 1e-12 * np.arange(len(s))
            elif rh < 0:
                s1 = min(math.sqrt(2 * aco.Es / TB1_TB0 * (aco.ftd - aco.fyd * (1 - TB1_TB0)) * fct / Ec), aco.fyd)
                s = np.unique(np.concatenate([[0.0], np.linspace(s1, aco.fyd, self.CURVO), np.linspace(aco.fyd, aco.ftd, self.CURVO)]))
                e = eps_m_arrancamento(s, aco)
            self.tab.append((e, s))
        self.nua = (np.array([0.0, ey, eu]), np.array([0.0, aco.fyd, aco.ftd]))

    def __call__(self, eps: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(σ, dσ/dε) em MPa."""
        s, t = np.zeros_like(eps), np.zeros_like(eps)
        for k, tab in enumerate(self.tab):
            meu = self.grupo == k
            for sinal, (e, v) in ((1.0, tab), (-1.0, self.nua)):
                q = meu & (sinal * eps >= 0 if sinal > 0 else eps < 0)
                if q.any():
                    x = np.abs(eps[q])
                    i = np.clip(np.searchsorted(e, x, side="right") - 1, 0, len(e) - 1)
                    inc = np.append(np.diff(v) / np.diff(e), 0.0)
                    t[q] = inc[i]
                    s[q] = sinal * (v[i] + inc[i] * (x - e[i]))
        return s, t


def _dkc2(e1: np.ndarray) -> np.ndarray:
    xs, ys = np.array(cs.KC2_EPS), np.array(cs.KC2_VAL)
    inc = np.append(np.diff(ys) / np.diff(xs), 0.0)
    d = inc[np.clip(np.searchsorted(xs, e1, side="right") - 1, 0, len(inc) - 1)]
    fim = (1 / cs.KC2_VAL[-1] - 1.2) / 55.0
    return np.where(e1 <= 0, 0.0, np.where(e1 > fim, -55.0 / (1.2 + 55.0 * np.maximum(e1, 0)) ** 2, d))


def _concreto(eps: np.ndarray, c: cs.Concreto, Ec: float, tangente: bool) -> tuple[np.ndarray, np.ndarray]:
    """σ (n, 3) e a matriz constitutiva (n, 3, 3) nos eixos globais, MPa: a tangente consistente das fissuras rotacionais
    (as direções principais giram com a deformação: Gxy = (σ1 − σ3)/(2(ε1 − ε3))) ou a secante da eq. 3.12."""
    if not tangente:
        s, D, _k = cs._concreto_vet(eps, c, Ec)
        return s, D
    ex, ey, gxy = eps.T
    cm, r = (ex + ey) / 2, np.hypot((ex - ey) / 2, gxy / 2)
    e1, e3 = cm + r, cm - r
    th = 0.5 * np.arctan2(gxy, ex - ey)
    k = cs._kc2_vet(e1)
    x3 = np.clip(-e3 / (k * cs.EPS_C2), 0.0, 1.0)
    f = c.fcd
    s3 = -k * f * x3 * (2 - x3)
    d33 = np.where((x3 > 0) & (x3 < 1), f / cs.EPS_C2 * 2 * (1 - x3), 0.0)          # ∂σ3/∂ε3
    d31 = -_dkc2(e1) * f * x3 ** 2                     # ∂σ3/∂ε1, pela redução de kc2
    x1 = np.clip(-e1 / cs.EPS_C2, 0.0, 1.0)
    s1 = -f * x1 * (2 - x1)
    d11 = np.where((x1 > 0) & (x1 < 1), f / cs.EPS_C2 * 2 * (1 - x1), 0.0)
    er = cs.RIGIDEZ_MIN * Ec
    G = np.where(e1 - e3 > 1e-14, (s1 - s3) / (2 * np.maximum(e1 - e3, 1e-14)), f / cs.EPS_C2)
    n = len(ex)
    co, si = np.cos(th), np.sin(th)
    T = np.empty((n, 3, 3))
    T[:, 0, 0], T[:, 0, 1], T[:, 0, 2] = co * co, si * si, co * si
    T[:, 1, 0], T[:, 1, 1], T[:, 1, 2] = si * si, co * co, -co * si
    T[:, 2, 0], T[:, 2, 1], T[:, 2, 2] = -2 * co * si, 2 * co * si, co * co - si * si
    Dp = np.zeros((n, 3, 3))
    Dp[:, 0, 0], Dp[:, 1, 1], Dp[:, 2, 2] = np.maximum(d11, er), np.maximum(d33, er), np.maximum(G, er)
    Dp[:, 1, 0] = d31
    s = np.stack([s1 * co * co + s3 * si * si, s1 * si * si + s3 * co * co, (s1 - s3) * co * si], axis=1)
    return s, T.transpose(0, 2, 1) @ Dp @ T


class Solucao:
    """Equilíbrio de `K(u)·u = P·f` com o deslocamento médio dos pontos carregados imposto (Batoz e Dhatt, 1979): Newton com
    a tangente consistente e, onde ela não avança, com a secante do livro."""

    def __init__(self, pl: MalhaPlana, F: np.ndarray, tol: float = 1e-3) -> None:
        self.pl, self.tol = pl, tol
        self.c, self.aco = pl.concreto, pl.aco
        self.Ec = self.c.E
        elems, segs = pl.montar()
        con = [e for e in elems if not e.placa]
        self.B = np.array([e.Bs for e in con])                                        # (m, 4, 3, 8)
        self.w = 1000.0 * np.array([e.w for e in con])                                # MPa·m³ → kN·m
        self.gl = np.array([e.gl for e in con])
        nd = 2 * pl.n_nos
        nu, E = 0.3, pl.E_placa
        Dpl = E / (1 - nu * nu) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
        pla = [e for e in elems if e.placa]
        kp = np.array([sum(1000.0 * w * B.T @ Dpl @ B for B, w in zip(e.Bs, e.w)) for e in pla]).reshape(-1, 8, 8)
        gp = np.array([e.gl for e in pla], int).reshape(-1, 8)
        lin = np.concatenate([np.repeat(gp, 8, axis=1).ravel(), np.arange(nd)])
        col = np.concatenate([np.tile(gp, (1, 8)).ravel(), np.arange(nd)])
        self.Kp = sp.csr_matrix((np.concatenate([kp.ravel(), pl.molas]), (lin, col)), shape=(nd, nd))
        self.bb = np.array([s.b for s in segs]).reshape(-1, 8)
        self.wb = 1000.0 * np.array([s.barra.As * w for s in segs for w in s.w])
        self.glb = np.repeat(np.array([s.gl for s in segs], int).reshape(-1, 8), 2, axis=0)
        phi = np.array([s.barra.phi for s in segs for _ in s.b])
        rho = np.array([s.barra.rho_ef or 0.0 for s in segs for _ in s.b])
        tcm = rho >= pl.rho_critica
        self.lei = _Aco(phi, rho, tcm, self.aco, self.c.fct, self.Ec, pl.arrancamento & (rho > 0) & ~tcm)
        usados = np.zeros(nd, bool)
        usados[pl.quads.ravel() * 2] = usados[pl.quads.ravel() * 2 + 1] = True
        usados[list(pl.fixos)] = False
        self.livres = np.flatnonzero(usados)
        self.f = F[self.livres]
        self.cu = self.f / np.abs(self.f).sum()
        # a matriz dos livres com padrão fixo: cada termo cai numa posição do CSC (np.bincount)
        nl = len(self.livres)
        novo = np.full(nd, -1)
        novo[self.livres] = np.arange(nl)
        g = np.concatenate([self.gl, self.glb])
        li, co = novo[np.repeat(g, 8, axis=1).ravel()], novo[np.tile(g, (1, 8)).ravel()]
        kp_l = self.Kp[self.livres][:, self.livres].tocoo()
        self.ok = (li >= 0) & (co >= 0)
        li, co = np.concatenate([li[self.ok], kp_l.row]), np.concatenate([co[self.ok], kp_l.col])
        chave, self.pos = np.unique(co.astype(np.int64) * nl + li, return_inverse=True)
        self.ind, self.ptr = chave % nl, np.searchsorted(chave // nl, np.arange(nl + 1))
        self.fixo = kp_l.data
        self.fatoracoes = 0

    def estado(self, u: np.ndarray, matriz: str | None):
        """(forças internas nos livres, matriz dos livres ou None)."""
        fi = self.Kp @ u
        eps = np.einsum("egij,ej->egi", self.B, u[self.gl]).reshape(-1, 3)
        s, D = _concreto(eps, self.c, self.Ec, matriz != "secante")
        np.add.at(fi, self.gl, np.einsum("eg,egij,egi->ej", self.w, self.B, s.reshape(-1, 4, 3)))
        eb = np.einsum("nj,nj->n", self.bb, u[self.glb])
        sb, tb = self.lei(eb)
        np.add.at(fi, self.glb, (self.wb * sb)[:, None] * self.bb)
        if matriz is None:
            return fi[self.livres], None
        DB = (self.w[..., None, None] * D.reshape(-1, 4, 3, 3)) @ self.B
        Kc = (self.B.transpose(0, 1, 3, 2) @ DB).sum(axis=1)
        Kb = (self.wb * np.maximum(tb, 1e-4 * self.aco.Es))[:, None, None] * (self.bb[:, :, None] * self.bb[:, None, :])
        v = np.concatenate([np.concatenate([Kc.ravel(), Kb.ravel()])[self.ok], self.fixo])
        return fi[self.livres], sp.csc_matrix((np.bincount(self.pos, v, len(self.ind)), self.ind, self.ptr))

    def equilibrar(self, u0: np.ndarray, P0: float, alvo: float, inicio: bool = False) -> tuple[np.ndarray, float] | None:
        """(u, P) em equilíbrio com c·u = alvo, ou None. Perto da solução, a tangente consistente com busca linear converge em
        poucas iterações; longe dela (primeira fissuração, `inicio`), a secante do livro em passos inteiros, sem exigir
        que o resíduo caia sempre, e a tangente no fim."""
        return (None if inicio else self._newton(u0, P0, alvo, 25, longe=False)) or self._newton(u0, P0, alvo, 70, longe=True)

    def _newton(self, u, P, alvo, max_iter: int, longe: bool):
        modo = "secante" if longe else "tangente"
        fi, K = self.estado(u, modo)
        nr, menor, sem_melhora = math.inf, math.inf, 0
        for it in range(max_iter):
            try:
                lu = splu(K, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.01, options={"SymmetricMode": True})
            except RuntimeError:
                return None
            self.fatoracoes += 1
            x = lu.solve(np.column_stack([P * self.f - fi, self.f]))
            cv = self.cu @ x[:, 1]
            if not np.isfinite(x).all() or abs(cv) < 1e-300:
                return None
            dP = (alvo - self.cu @ u[self.livres] - self.cu @ x[:, 0]) / cv
            du = x[:, 0] + dP * x[:, 1]
            melhor = None
            for a in (1.0,) if longe or it == 0 else (1.0, 0.5, 0.25, 0.1):
                ut = u.copy()
                ut[self.livres] += a * du
                Pt = P + a * dP
                nt = np.linalg.norm(Pt * self.f - self.estado(ut, None)[0]) / max(np.linalg.norm(Pt * self.f), 1e-9)
                if melhor is None or nt < melhor[0]:
                    melhor = (nt, ut, Pt)
                if nt < nr:
                    break
            nr, u, P = melhor
            if nr <= self.tol and abs(self.cu @ u[self.livres] - alvo) <= self.tol * abs(alvo):
                return u, P
            sem_melhora = 0 if nr < 0.8 * menor else sem_melhora + 1
            menor = min(menor, nr)
            if sem_melhora > (18 if longe else 5) or np.abs(u).max() > 1.0 or nr > 1e3:
                return None
            if longe:
                modo = "tangente" if nr < 0.03 else "secante"
            fi, K = self.estado(u, modo)
        return None

    def parada(self, u: np.ndarray) -> str:
        """Critério de parada do livro (3.6.7) que o estado passou, ou vazio."""
        ev = cs._principais(np.einsum("egij,ej->egi", self.B, u[self.gl]).reshape(-1, 3))
        if ev[:, -1].max() > cs.EPS_PARADA_TRACAO:
            return "deformação de tração do concreto acima de 7 %"
        if -ev[:, 0].min() > cs.EPS_PARADA_COMPRESSAO:
            return "deformação de compressão do concreto acima de 5 %"
        s = self.tensao_aco(u)
        if len(s) and np.abs(s).max() >= self.aco.ftd * (1 - 1e-6):
            return "armadura na resistência de ruptura (ftd) na fissura"
        return ""

    def tensao_aco(self, u: np.ndarray) -> np.ndarray:
        """σ na fissura (trechos, 2 pontos), MPa."""
        return self.lei(np.einsum("nj,nj->n", self.bb, u[self.glb]))[0].reshape(-1, 2)

    def caminho(self, u_el: np.ndarray, P_el: float = 1.0, passo: float = 0.5, avanco=None):
        """Os estados equilibrados [(P, u)] até o pico e o motivo da parada. `u_el`: solução elástica da carga de referência; o
        primeiro passo é `passo` vezes o deslocamento dela, e os outros crescem ou se dividem conforme a convergência."""
        ref = float(self.cu @ u_el[self.livres])
        if ref <= 0:
            raise ModeloInvalido("as cargas não deslocam a estrutura no sentido delas; confira os apoios")
        estados, d, dd = [(0.0, np.zeros_like(u_el), 0.0)], 0.0, passo * ref
        minimo, motivo, quedas = dd / 64, "", 0
        while len(estados) < 200:
            P, u, _ = estados[-1]
            if d == 0:
                novo = self.equilibrar(u_el * (dd / ref), P_el * dd / ref, dd, inicio=True)
            else:
                Pa, ua, da = estados[-2]
                prev = u + (u - ua) * dd / (d - da)
                novo = self.equilibrar(prev, P, d + dd) if len(estados) > 2 else None
                novo = novo or self.equilibrar(u, P, d + dd)
            fim = self.parada(novo[0]) if novo else ""
            if novo is None or fim:
                motivo = fim or motivo
                dd /= 2
                if dd < (minimo if not fim or not d else max(minimo, d / 100)):
                    break
                continue
            d += dd
            estados.append((novo[1], novo[0], d))
            motivo = ""
            if avanco:
                avanco(novo[1])
            quedas = quedas + 1 if novo[1] < max(e[0] for e in estados) else 0
            if quedas >= 2 or novo[1] < 0.97 * max(e[0] for e in estados):
                break
            # passo de até 4 vezes o primeiro; com a carga de referência pequena, de até um décimo do já andado
            dd = min(1.5 * dd, max(4 * passo * ref, d / 10)) if not fim else dd
        return estados, motivo

    def no_fator_um(self, estados: list) -> list:
        """Acrescenta o estado da própria carga da combinação (P = 1), entre os dois passos vizinhos dela."""
        for k in range(1, len(estados)):
            (Pa, ua, da), (Pb, ub, db) = estados[k - 1], estados[k]
            if Pa < 1.0 < Pb and min(1 - Pa, Pb - 1) > 0.002:
                for it in range(12):
                    # corda; a cada três passos, a metade: com a curva dobrada no intervalo, a corda anda pouco
                    a = 0.5 if it % 3 == 2 else (1.0 - Pa) / (Pb - Pa)
                    d = da + a * (db - da)
                    novo = self.equilibrar(ua + a * (ub - ua), 1.0, d, inicio=k == 1)
                    if novo is None:
                        return estados
                    if abs(novo[1] - 1) <= 0.002:
                        return [*estados[:k], (novo[1], novo[0], d), *estados[k:]]
                    if novo[1] < 1:
                        Pa, ua, da = novo[1], novo[0], d
                    else:
                        Pb, ub, db = novo[1], novo[0], d
        return estados


# ------------------------------------------------------------------------------------------------ análise
@dataclass
class ResultadoArmado:
    modelo: Modelo
    malha: mm.MalhaGerada
    combinacao: str
    fator: float                                  # carga última / carga da combinação
    motivo: str
    fatores: list[float]                          # de cada estado equilibrado
    u: np.ndarray                                 # (estados, nós, 2)
    plana: MalhaPlana
    no: np.ndarray                                # nó da malha de cada nó de resultado (as placas ficam de fora)
    quads: np.ndarray                             # elementos de concreto nos nós de resultado
    rho_ef: list[float | None]
    sigma_s: np.ndarray                           # (estados, trechos), MPa, tensão na fissura
    avisos: list[str] = field(default_factory=list)
    _Bs: np.ndarray | None = None

    def estado_da_combinacao(self) -> int:
        """O estado equilibrado mais próximo da carga da combinação (fator 1), se ela não passa da última."""
        return int(np.abs(np.array(self.fatores) - min(1.0, self.fator)).argmin())

    def gauss(self, k: int) -> dict[str, np.ndarray]:
        """Nos pontos de Gauss do concreto (m, 4): ε1, ε3, σc3 (MPa, negativa na compressão), kc2, o aproveitamento σc3/(kc2·fcd) e a direção
        (rad) da tração principal."""
        q = self.plana.quads[~self.plana.placa]
        eps = np.einsum("egij,ej->egi", self._Bs, self.u[k][q].reshape(len(q), 8)).reshape(-1, 3)
        c = self.plana.concreto
        cm, r = (eps[:, 0] + eps[:, 1]) / 2, np.hypot((eps[:, 0] - eps[:, 1]) / 2, eps[:, 2] / 2)
        s, kc = cs._tensao_concreto_vet(c, -(cm - r), cm + r)
        th = 0.5 * np.arctan2(eps[:, 2], eps[:, 0] - eps[:, 1])
        return {n: v.reshape(-1, 4) for n, v in (("e1", cm + r), ("e3", cm - r), ("sc3", -s), ("kc2", kc),
                                                 ("uso", s / (kc * c.fcd)), ("th", th))}


# grandezas da carga última: nome → (rótulo, unidade, título na escala de cores)
GRANDEZAS = {"sc3": ("Compressão no concreto σc3", "MPa", "Concreto"), "uso": ("Aproveitamento do concreto", "%", "Aproveitamento"),
             "kc2": ("Redução pela fissuração kc2", "", "kc2"), "e1": ("Deformação de tração ε1", "‰", "Tração"),
             "aco": ("Tensão nas armaduras", "MPa", "Aço"), "u": ("Deslocamento total", "mm", "Deslocamento")}
_FATOR = {"uso": 100.0, "e1": 1000.0}
_CANTO_DO_GAUSS = [0, 2, 3, 1]                    # ponto de Gauss mais perto de cada canto do elemento


class EstadoArmado:
    """Um passo de carga de `ResultadoArmado`, com o que o desenho pede de um resultado: só o concreto; as chapas de aço
    aparecem pelo contorno."""

    def __init__(self, r: ResultadoArmado, k: int) -> None:
        self.r, self.k, self.modelo = r, k, r.modelo
        concreto = ~r.plana.placa
        self.malha = replace(r.malha, quads=r.malha.quads[concreto], area=np.asarray(r.malha.area)[concreto])
        self.no, self.quads = r.no, r.quads
        self._g = None

    @property
    def gauss(self) -> dict[str, np.ndarray]:
        if self._g is None:
            self._g = self.r.gauss(self.k)
        return self._g

    def envoltoria(self, nome: str) -> list[str]:
        return [nome]

    def deslocamentos(self, nome: str) -> np.ndarray:
        u = np.zeros((len(self.malha.nos), 6))
        u[:, [0, 2]] = self.r.u[self.k]
        return u

    def campo(self, grandeza: str, nome: str = "", face: str = "") -> np.ndarray:
        """Valor em cada nó de resultado: a média dos pontos de Gauss mais próximos, sem extrapolar (o concreto não é linear, e
        a extrapolação passaria da resistência)."""
        if grandeza == "u":
            return 1000.0 * np.linalg.norm(self.r.u[self.k], axis=1)[self.no]
        v = self.gauss[grandeza][:, _CANTO_DO_GAUSS] * _FATOR.get(grandeza, 1.0)
        n = len(self.no)
        return np.bincount(self.quads.ravel(), v.ravel(), n) / np.bincount(self.quads.ravel(), minlength=n)

    def principais(self, nome: str = "", face: str = ""):
        """No centro de cada elemento, como em `analise.Resultado`: o concreto fissurado só tem a compressão σc3."""
        g = self.gauss
        th = g["th"]
        a = 0.5 * np.arctan2(np.sin(2 * th).mean(axis=1), np.cos(2 * th).mean(axis=1))
        z = np.zeros(len(a))
        s = g["sc3"].mean(axis=1)
        return z, s, np.stack([np.cos(a), z, np.sin(a)], axis=1), np.stack([-np.sin(a), z, np.cos(a)], axis=1)

    @property
    def aco(self) -> tuple[np.ndarray, np.ndarray]:
        """(pontas dos trechos (n, 2, 3), tensão na fissura em MPa)."""
        s = self.r.plana.segmentos
        p = np.array([[(*a, 0.0), (*b, 0.0)] for _, a, b in s], float).reshape(-1, 2, 3)[:, :, [0, 2, 1]]
        return p, self.r.sigma_s[self.k]


def _conferir(m: Modelo, g: mm.MalhaGerada) -> cs.Concreto:
    if m.tipo != PLANO or m.deformacao_plana:
        raise ModeloInvalido("o cálculo com armaduras é do modelo 2D no plano X × Z, em estado plano de tensão")
    if g.trechos:
        raise ModeloInvalido("o cálculo com armaduras trata só áreas; tire as barras de pórtico do modelo")
    fcks = {x.fck: x for a in m.areas if not a.abertura and (x := m.material(m.espessura(a.espessura).material)).fck}
    if not fcks:
        raise ModeloInvalido("nenhuma área é de concreto")
    if len(fcks) > 1:
        raise ModeloInvalido("use um só concreto nas áreas do cálculo com armaduras")
    if not m.armaduras:
        raise ModeloInvalido("desenhe as armaduras antes de calcular a carga última")
    a = m.armado
    if a.eps_uk <= 1.05 * a.fyk / a.gama_s / 200000.0:
        raise ModeloInvalido("a deformação última do aço εuk é menor que a de escoamento")
    if a.ftk < a.fyk:
        raise ModeloInvalido("a resistência do aço ftk é menor que o escoamento fyk")
    fck, material = next(iter(fcks.items()))
    return cs.Concreto(fck, a.gama_c, a.alfa_c, material.e)


def montar(m: Modelo, combinacao: str, malha: mm.MalhaGerada | None = None) -> tuple[MalhaPlana, mm.MalhaGerada, list]:
    """A malha com as armaduras, os apoios e as cargas da combinação (ou caso)."""
    an.conferir(m)
    g = malha or mm.gerar(m)
    concreto = _conferir(m, g)
    a = m.armado
    # aço sem encruamento (ftk = fyk): 0,1 % de subida até a ruptura, para a lei continuar crescente
    aco = cs.Aco(a.fyk, max(a.ftk, 1.001 * a.fyk), a.eps_uk, gama_s=a.gama_s)
    esp = {x.id: m.espessura(x.espessura) for x in m.areas if not x.abertura}
    mat = {k: m.material(e.material) for k, e in esp.items()}
    t = np.array([esp[k].t for k in g.area.tolist()])
    placa = np.array([not mat[k].fck for k in g.area.tolist()])
    E_placa = {mat[k].e for k in esp if not mat[k].fck}
    if len(E_placa) > 1:
        raise ModeloInvalido("use um só aço nas placas do cálculo com armaduras")
    nos = g.nos[:, [0, 2]]
    barras, ramos = [], []
    for x in m.armaduras:
        for p, q in linhas(x):
            barras.append(BarraMEF(tuple(p), tuple(q), x.n * math.pi * (x.phi / 1000) ** 2 / 4, x.phi / 1000, None, x.id))
            ramos.append(x.n)
    rho = [None] * len(barras)
    if a.enrijecimento:
        largura = float(np.median(t[~placa]))
        rho = taxas_efetivas(barras, largura, _contorno(g.quads[~placa], nos), aco.ftk, concreto.fct, ramos)
        barras = [BarraMEF(b.p0, b.p1, b.As, b.phi, r, b.dono) for b, r in zip(barras, rho)]
    F, preso, mola = an.cargas_e_apoios(m, g, combinacao)
    if np.abs(F[:, 4]).max() > 1e-9:
        raise ModeloInvalido("momento aplicado num ponto não entra no cálculo com armaduras; use um binário de forças")
    if not np.abs(F[:, [0, 2]]).max() > 0:
        raise ModeloInvalido(f"não há carga em «{combinacao}»")
    fixos = {2 * n + d: 0.0 for d, gl in enumerate((0, 2)) for n in np.flatnonzero(preso[:, gl]).tolist()}
    pl = MalhaPlana(nos, g.quads, t, placa, concreto, aco, E_placa.pop() if E_placa else 210000.0, barras, fixos,
                    np.zeros(2 * len(nos)), mola[:, [0, 2]].ravel(), a.arrancamento)
    return pl, g, [F[:, [0, 2]].ravel(), rho]


def calcular(m: Modelo, combinacao: str, malha: mm.MalhaGerada | None = None, avanco=None) -> ResultadoArmado:
    """Carga última da peça armada sob as cargas da combinação crescendo juntas, com todos os estados do caminho até o pico.
    `avanco(fator)` é chamado a cada estado equilibrado."""
    pl, g, (F, rho) = montar(m, combinacao, malha)
    s = Solucao(pl, F)
    u_el = an.calcular(replace(m, p_delta=False), g).deslocamentos(combinacao)[:, [0, 2]].ravel()
    estados, motivo = s.caminho(u_el, avanco=avanco)
    if len(estados) == 1:
        raise ModeloInvalido("não há equilíbrio nem com uma fração pequena da carga: confira apoios e armaduras")
    estados = s.no_fator_um(estados)
    pico = int(np.argmax([e[0] for e in estados]))
    avisos = list(g.avisos) + an.cargas_fora_do_plano(m)
    if not motivo or pico < len(estados) - 1:
        (Pa, _, da), (Pb, _, db) = estados[max(pico - 1, 0)], estados[pico]
        inclinacao = (Pb - Pa) / (db - da) * estados[1][2] / estados[1][0]        # sobre a do começo
        motivo = MAXIMO
        if pico == len(estados) - 1 and inclinacao > 0.05:
            motivo = DIVERGIU
            avisos.append("A solução deixou de convergir com a carga ainda crescendo, pelo amolecimento do concreto comprimido e "
                          "fissurado (livro do CSFM, 3.6.7): o resultado é o do último passo em equilíbrio. Malha mais aberta, de 5 a "
                          "25 elementos na altura da peça, ou armadura na zona fissurada costumam resolver.")
    estados = estados[1:pico + 1]
    us = np.array([e[1] for e in estados])
    sig = np.array([s.tensao_aco(u) for u in us])
    sig = np.take_along_axis(sig, np.abs(sig).argmax(axis=2)[..., None], axis=2)[..., 0] if sig.size else sig.reshape(len(us), 0)
    cq = g.quads[~pl.placa]
    no, pos = np.unique(cq, return_inverse=True)
    if m.armado.enrijecimento:
        poucas = sorted({b.dono for (b, _p, _q), v in zip(pl.segmentos, np.abs(sig[-1])) if (b.rho_ef or 0.0) < pl.rho_critica
                         and v > 0.5 * pl.aco.fyd})
        quais = f"Armadura {', '.join(map(str, poucas[:8]))}{'…' if len(poucas) > 8 else ''}"
        if poucas and m.armado.arrancamento:
            avisos.append(f"{quais} calculada pelo arrancamento, por ter pouco aço para distribuir as fissuras. Vale para estribo; se for barra "
                          "principal isolada, a carga última pode sair cerca de 10 % maior que sem essa opção (Armaduras): use a menor.")
        elif poucas:
            avisos.append(f"{quais} com menos aço que o preciso para "
                          "distribuir as fissuras: sem o arrancamento da barra (livro do CSFM, 6.4.3), a carga última pode sair de 15 a "
                          "20 % acima da real no caso de estribos. Ligue essa opção em Armaduras e use a menor das duas cargas.")
    P = [float(e[0]) for e in estados]
    return ResultadoArmado(m, g, combinacao, P[-1], motivo, P, us.reshape(len(us), -1, 2), pl, no, pos.reshape(cq.shape), rho, sig,
                           avisos, s.B)
