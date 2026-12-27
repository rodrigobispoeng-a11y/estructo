"""MF.1: discretização do modelo de elementos finitos. Sem Qt; numpy e scipy (Delaunay).

A malha é sempre conforme (áreas vizinhas usam os mesmos nós na borda comum) e só de quadriláteros:
1. pontos obrigatórios: os vértices, os pontos do modelo e as pontas de barras sobre as bordas e dentro das áreas. O trecho de
   borda entre dois pontos obrigatórios seguidos divide-se em partes iguais, sempre um número par, pela mesma conta
   para todas as áreas que o usam: por isso as bordas casam;
2. área com todos os lados (e linhas internas) paralelos a dois eixos perpendiculares: grade retangular pelas coordenadas
   obrigatórias. As linhas da grade que chegam às bordas viram pontos obrigatórios das áreas vizinhas (laço até estabilizar);
3. quadrilátero sem nada dentro e com o mesmo número de divisões em lados opostos: interpolação transfinita bilinear;
4. o resto (contorno qualquer, furo circular): pontos internos numa quadtree graduada pelo tamanho do elemento, Delaunay,
   junção dos triângulos aos pares em quadriláteros e uma subdivisão (quadrilátero em 4, triângulo que sobrou em 3).
   Tirando os pontos internos de dentro do círculo de cada trecho de borda como diâmetro, o trecho aparece na
   triangulação (critério do círculo vazio de Delaunay).
As barras são divididas em todos os nós que ficam sobre elas; a barra desenhada sobre uma laje ou uma parede liga-se à
malha sem mais nada.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np

from estructo.mef.modelo import Area, Modelo, ModeloInvalido

TOL = 1e-5                      # m: nós a menos disso são o mesmo
MAXIMO_ELEMENTOS = 40000        # acima disso a malha é recusada, com o tamanho de elemento sugerido


@dataclass
class TrechoBarra:
    barra: int                  # id da barra
    i: int                      # nós da malha
    j: int
    s0: float                   # m, do início da barra
    s1: float


@dataclass
class MalhaGerada:
    nos: np.ndarray                                             # (n, 3)
    quads: np.ndarray                                           # (m, 4), anti-horários no plano (e1, e2) da área
    area: np.ndarray                                            # (m,) id da área de cada elemento
    trechos: list[TrechoBarra] = field(default_factory=list)
    no_do_ponto: dict[int, int] = field(default_factory=dict)   # id do ponto → nó
    eixos: dict[int, np.ndarray] = field(default_factory=dict)  # id da área → linhas e1, e2, e3
    avisos: list[str] = field(default_factory=list)
    hexas: np.ndarray = field(default_factory=lambda: np.zeros((0, 8), int))       # sólidos: base anti-horária e topo
    solido: np.ndarray = field(default_factory=lambda: np.zeros(0, int))           # id do sólido de cada um

    @cached_property
    def _pele(self) -> tuple[np.ndarray, np.ndarray]:
        from estructo.mef import malha_solidos as ms
        k = ms.pele(self.hexas)
        return ms.faces_dos_elementos(self.hexas)[k], k // 6

    @property
    def pele_quads(self) -> np.ndarray:
        """As faces de elemento sólido à vista, com a normal para fora."""
        return self._pele[0]

    @property
    def pele_dono(self) -> np.ndarray:
        return self.solido[self._pele[1]]

    @cached_property
    def arestas(self) -> np.ndarray:
        """Lados dos elementos (dos sólidos, os à vista), sem repetir (n, 2)."""
        q = np.concatenate([self.quads, self.pele_quads]) if len(self.hexas) else self.quads
        if not len(q):
            return np.zeros((0, 2), int)
        a, b = q.ravel(), np.roll(q, -1, axis=1).ravel()
        n = len(self.nos)
        chave = np.unique(np.minimum(a, b).astype(np.int64) * n + np.maximum(a, b))
        return np.column_stack([chave // n, chave % n])

    def nos_no_segmento(self, a, b, tol: float = TOL) -> np.ndarray:
        """Nós sobre o segmento, do início para o fim."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        d = (b - a) / L
        r = self.nos - a
        s = r @ d
        fora = np.linalg.norm(r - s[:, None] * d, axis=1)
        k = np.flatnonzero((fora <= tol) & (s >= -tol) & (s <= L + tol))
        return k[np.argsort(s[k], kind="stable")]


def eixos_da_area(pts: np.ndarray, nome: str = "área", dica: str = "; divida-a em triângulos") -> np.ndarray:
    """Eixos locais 1, 2 e 3 (linhas) da área de contorno `pts`, os do SAP2000: o eixo 2 sobe (projeção de Z no plano)
    ou, na área horizontal, é o +Y; o eixo 1 é horizontal; 3 = 1 × 2. O 3 da área inclinada aponta para cima, para a face
    +3 ser sempre a de cima; na vertical, o eixo 1 aponta para +X (ou +Y). Contorno fora de um plano é recusado."""
    n = np.zeros(3)
    d = pts - pts[0]
    for a, b in zip(d, np.roll(d, -1, axis=0)):                  # normal de Newell, serve a contorno não convexo
        n += _vetorial(a, b)
    if np.linalg.norm(n) <= 1e-10:
        raise ModeloInvalido(f"{nome}: contorno sem área")
    n /= np.linalg.norm(n)
    diag = np.ptp(pts, axis=0).max()
    if np.abs((pts - pts[0]) @ n).max() > max(1e-4 * diag, TOL):
        raise ModeloInvalido(f"{nome}: os pontos do contorno não estão num plano{dica}")
    if abs(n[2]) > 1.0 - 1e-9:
        return np.eye(3)
    e2 = np.array([0.0, 0.0, 1.0]) - n[2] * n
    e2 /= np.linalg.norm(e2)
    e1 = _vetorial(e2, n)
    k = 0 if abs(e1[0]) > 1e-9 else 1
    if (n[2] < 0) if abs(n[2]) > 1e-6 else (e1[k] < 0):
        e1 = -e1
    return np.vstack([e1, e2, _vetorial(e1, e2)])


def _vetorial(a, b) -> np.ndarray:
    """a × b de dois vetores: o `np.cross` custa vinte vezes isto, e as macros de ligação o chamam milhares de vezes (MET.36)."""
    (ax, ay, az), (bx, by, bz) = a.tolist(), b.tolist()
    return np.array([ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx])


# ------------------------------------------------------------------------------------------------ geometria no plano
def _area2(p) -> float:
    p = np.asarray(p, float)
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


TRECHOS_P_DELTA = 8       # por barra, no mínimo: com 1, a carga crítica da biapoiada sai 22 % acima da de Euler


def _dentro(q: np.ndarray, pol: np.ndarray) -> np.ndarray:
    """Pontos (n, 2) estritamente dentro do polígono (paridade do raio horizontal; a borda não importa a quem chama)."""
    x, y = q[:, 0], q[:, 1]
    r = np.zeros(len(q), bool)
    for (ax, ay), (bx, by) in zip(pol, np.roll(pol, -1, axis=0)):
        cruza = (ay > y) != (by > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            r ^= cruza & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    return r


def _dist(q: np.ndarray, a, b) -> np.ndarray:
    d = b - a
    t = np.clip(((q - a) @ d) / float(d @ d), 0.0, 1.0)
    return np.linalg.norm(q - (a + t[:, None] * d), axis=1)


def _simples(p: np.ndarray) -> bool:
    n = len(p)

    def lado(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    for i in range(n):
        a, b = p[i], p[(i + 1) % n]
        for j in range(i + 2, n):
            if (j + 1) % n == i:
                continue
            c, d = p[j], p[(j + 1) % n]
            if lado(a, b, c) * lado(a, b, d) < 0 and lado(c, d, a) * lado(c, d, b) < 0:
                return False
    return True


class _Face:
    """Uma área no plano dela: contorno, aberturas e o que está dentro (linhas e pontos obrigatórios)."""

    def __init__(self, a: Area, contorno: np.ndarray) -> None:
        self.id, self.nome = a.id, f"Área {a.id}"
        self.eixos = eixos_da_area(contorno, self.nome)
        self.origem = contorno[0]
        self.contorno = self.local(contorno)
        if not _simples(self.contorno):
            raise ModeloInvalido(f"{self.nome}: o contorno cruza a si mesmo; desenhe os pontos em ordem")
        if _area2(self.contorno) < 0:
            self.contorno = self.contorno[::-1]
        self.furos: list[np.ndarray] = []
        self.linhas: list[tuple[np.ndarray, np.ndarray]] = []
        self.pontos: list[np.ndarray] = []

    def local(self, p) -> np.ndarray:
        return (np.atleast_2d(p) - self.origem) @ self.eixos[:2].T

    def global_(self, q) -> np.ndarray:
        return self.origem + np.atleast_2d(q) @ self.eixos[:2]

    def no_plano(self, p) -> np.ndarray:
        return np.abs((np.atleast_2d(p) - self.origem) @ self.eixos[2]) <= TOL

    def dentro(self, q) -> np.ndarray:
        """Dentro do concreto: no contorno e fora das aberturas."""
        r = _dentro(q, self.contorno)
        for f in self.furos:
            r &= ~_dentro(q, f)
        return r

    def segmentos(self) -> list[tuple[np.ndarray, np.ndarray]]:
        s = []
        for pol in (self.contorno, *self.furos):
            s += list(zip(pol, np.roll(pol, -1, axis=0)))
        return s + self.linhas

    def direcao_ortogonal(self) -> np.ndarray | None:
        """Matriz (linhas u, v) dos eixos a que todos os lados e linhas são paralelos, ou None."""
        segs = self.segmentos()
        d = segs[0][1] - segs[0][0]
        u = d / np.linalg.norm(d)
        # o par de eixos com u mais perto do eixo local 1 (só para a ordem dos elementos ser previsível)
        if abs(u[0]) < abs(u[1]):
            u = np.array([u[1], -u[0]])
        if u[0] < 0:
            u = -u
        r = np.array([u, [-u[1], u[0]]])
        for a, b in segs:
            w = r @ (b - a)
            if min(abs(w)) > TOL:
                return None
        return r


class _Obrigatorios:
    """Pontos obrigatórios no espaço, sem repetição (grade de TOL com as células vizinhas)."""

    def __init__(self) -> None:
        self.p: list[np.ndarray] = []
        self._celulas: dict[tuple, list[int]] = defaultdict(list)

    def incluir(self, p) -> bool:
        p = np.asarray(p, float)
        c = np.floor(p / (4 * TOL)).astype(int)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for k in self._celulas.get((c[0] + dx, c[1] + dy, c[2] + dz), ()):
                        if np.abs(self.p[k] - p).max() <= TOL:
                            return False
        self._celulas[tuple(c)].append(len(self.p))
        self.p.append(p)
        return True

    def matriz(self) -> np.ndarray:
        return np.array(self.p).reshape(-1, 3)

    def no_segmento(self, todos: np.ndarray, a, b) -> np.ndarray:
        """Parâmetros t (0 a 1, com as pontas) dos obrigatórios sobre o segmento."""
        d = b - a
        L = np.linalg.norm(d)
        r = todos - a
        t = (r @ d) / L ** 2
        k = (np.linalg.norm(r - t[:, None] * d, axis=1) <= TOL) & (t > TOL / L) & (t < 1 - TOL / L)
        return np.r_[0.0, np.sort(t[k]), 1.0]


def _divisoes(L: float, h: float) -> int:
    return 2 * max(1, math.ceil(L / (2 * h) - 1e-6))


def _dividir(ts: np.ndarray, L: float, h: float) -> np.ndarray:
    """Parâmetros de todos os nós do segmento: cada trecho entre obrigatórios em partes iguais, em número par."""
    saida = [0.0]
    for t0, t1 in zip(ts[:-1], ts[1:]):
        n = _divisoes((t1 - t0) * L, h)
        saida += list(t0 + (t1 - t0) * np.arange(1, n + 1) / n)
    return np.array(saida)


# ------------------------------------------------------------------------------------------------ malhas de uma face
def _coordenadas(face: _Face, r: np.ndarray, obrig: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Coordenadas obrigatórias u e v da face ortogonal: vértices, linhas e pontos obrigatórios nela."""
    q = [np.array(s) for s in face.segmentos()]
    pts = np.concatenate(q + ([np.array(face.pontos)] if face.pontos else []))
    k = face.no_plano(obrig)
    loc = face.local(obrig[k]) if k.any() else np.zeros((0, 2))
    if len(loc):
        perto = np.zeros(len(loc), bool)
        for a, b in face.segmentos():
            perto |= _dist(loc, a, b) <= TOL
        pts = np.concatenate([pts, loc[perto]])
    w = pts @ r.T
    return _unicos(w[:, 0]), _unicos(w[:, 1])


def _unicos(v: np.ndarray) -> np.ndarray:
    v = np.sort(v)
    return v[np.r_[True, np.diff(v) > TOL]]


def _grade_ortogonal(face: _Face, r: np.ndarray, us: np.ndarray, vs: np.ndarray, h: float):
    def linhas(c):
        L = c[-1] - c[0]
        return c[0] + L * _dividir((c - c[0]) / L, L, h)
    gu, gv = linhas(us), linhas(vs)
    if len(gu) * len(gv) > 4 * MAXIMO_ELEMENTOS:
        raise _malha_grande()
    mu, mv = (gu[:-1] + gu[1:]) / 2, (gv[:-1] + gv[1:]) / 2
    U, V = np.meshgrid(mu, mv, indexing="ij")
    ativo = face.dentro(np.column_stack([U.ravel(), V.ravel()]) @ r).reshape(U.shape)
    i, j = np.nonzero(ativo)
    nv = len(gv)
    quads = np.column_stack([i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1])
    P, Q = np.meshgrid(gu, gv, indexing="ij")
    nos = np.column_stack([P.ravel(), Q.ravel()]) @ r
    usados, inverso = np.unique(quads, return_inverse=True)
    return nos[usados], inverso.reshape(-1, 4)


def _transfinita(lados: list[np.ndarray]):
    """Quadrilátero de lados (n + 1, 2), anti-horários, com o mesmo número de divisões em lados opostos."""
    b, d, t, e = lados[0], lados[1], lados[2][::-1], lados[3][::-1]      # baixo, direita, cima (→), esquerda (↑)
    n, m = len(b) - 1, len(d) - 1
    xi, eta = np.arange(n + 1)[:, None, None] / n, np.arange(m + 1)[None, :, None] / m
    c = ((1 - xi) * (1 - eta) * b[0] + xi * (1 - eta) * b[-1] + xi * eta * t[-1] + (1 - xi) * eta * t[0])
    p = (1 - eta) * b[:, None] + eta * t[:, None] + (1 - xi) * e[None] + xi * d[None] - c
    i, j = (k.ravel() for k in np.meshgrid(np.arange(n), np.arange(m), indexing="ij"))
    k = m + 1
    return p.reshape(-1, 2), np.column_stack([i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1])


def _livre(face: _Face, segs: list[np.ndarray], soltos: np.ndarray, h: float):
    """Contorno qualquer: `segs` são os segmentos já divididos (nós finos); a triangulação usa um nó sim, um não."""
    from scipy.spatial import Delaunay
    borda = np.concatenate([s[::2] for s in segs] + ([soltos] if len(soltos) else []))
    borda = borda[_indices_unicos(borda)]
    ini = np.concatenate([s[:-1:2] for s in segs])
    fim = np.concatenate([s[2::2] for s in segs])
    meio, comp = (ini + fim) / 2, np.linalg.norm(fim - ini, axis=1)
    H = 2 * h

    def tamanho(q):
        """Lado do triângulo em q: cresce do trecho de borda mais próximo até 2·h."""
        s = np.full(len(q), H)
        for k0 in range(0, len(meio), 256):
            d = np.linalg.norm(q[:, None] - meio[None, k0:k0 + 256], axis=2)
            s = np.minimum(s, (comp[k0:k0 + 256] + 0.5 * d).min(axis=1))
        return s
    lo, hi = face.contorno.min(axis=0), face.contorno.max(axis=0)
    n = np.maximum(1, np.ceil((hi - lo) / H - 1e-6)).astype(int)
    if n[0] * n[1] > MAXIMO_ELEMENTOS:
        raise _malha_grande()
    d0 = (hi - lo) / n
    # células centradas nos nós da grade (e não entre eles): perto de uma borda reta os quadriláteros saem alinhados a ela
    gx, gy = np.meshgrid(lo[0] + d0[0] * np.arange(n[0] + 1), lo[1] + d0[1] * np.arange(n[1] + 1))
    cel, lado = np.column_stack([gx.ravel(), gy.ravel()]), d0.copy()
    internos = []
    for _ in range(12):
        fina = tamanho(cel) < 0.75 * lado.max()
        internos.append(cel[~fina])
        cel = cel[fina]
        if not len(cel):
            break
        lado = lado / 2
        cel = np.concatenate([cel + 0.5 * lado * np.array(s) for s in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        if len(cel) > 2 * MAXIMO_ELEMENTOS:
            raise _malha_grande()
    internos = np.concatenate(internos)
    internos = internos[face.dentro(internos)]
    for m0, c0 in zip(meio, comp):
        internos = internos[np.linalg.norm(internos - m0, axis=1) > 0.62 * c0]
    if len(soltos):
        for p in soltos:
            internos = internos[np.linalg.norm(internos - p, axis=1) > 0.5 * tamanho(p[None])[0]]
    p = np.concatenate([borda, internos])
    fixos = len(borda)
    tri = None
    for passo in range(4):                                       # suavização: cada interno no centro dos vizinhos
        tri = Delaunay(p).simplices
        tri = tri[face.dentro(p[tri].mean(axis=1))]
        if passo == 3 or not len(internos):
            break
        ar = np.unique(np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1), axis=0)
        soma, cont = np.zeros_like(p), np.zeros(len(p))
        for a, b in (ar.T, ar.T[::-1]):
            np.add.at(soma, a, p[b])
            np.add.at(cont, a, 1)
        novo = p.copy()
        mexe = np.arange(fixos, len(p))
        mexe = mexe[cont[mexe] > 0]
        novo[mexe] = 0.5 * p[mexe] + 0.5 * soma[mexe] / cont[mexe][:, None]
        for m0, c0 in zip(meio, comp):                           # sem entrar no círculo dos trechos de borda
            ruim = mexe[np.linalg.norm(novo[mexe] - m0, axis=1) <= 0.55 * c0]
            novo[ruim] = p[ruim]
        p = novo
    q = p[tri]
    a2 = ((q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0]))
    tri = np.where((a2 < 0)[:, None], tri[:, [0, 2, 1]], tri)[np.abs(a2) > 1e-12]
    alvo = _area2(face.contorno) - sum(abs(_area2(f)) for f in face.furos)
    if abs(np.abs(a2).sum() / 2 - alvo) > 1e-4 * alvo:
        raise ModeloInvalido(f"{face.nome}: a malha não fechou o contorno; diminua o tamanho do elemento")
    arestas = {(int(a), int(b)) for t in tri for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))}
    arestas |= {(b, a) for a, b in arestas}
    ka, kb = _mais_perto(p[:fixos], ini), _mais_perto(p[:fixos], fim)
    travadas = {(int(a), int(b)) for a, b in zip(ka, kb)}
    if not travadas <= arestas:
        raise ModeloInvalido(f"{face.nome}: a malha não respeitou uma borda ou linha interna; diminua o tamanho do "
                             "elemento")
    pn, qn = _quadrangular(p, tri, travadas | {(b, a) for a, b in travadas})
    finos = np.concatenate([*segs, soltos.reshape(-1, 2)])
    from scipy.spatial import cKDTree
    return _suavizar(pn, qn, cKDTree(finos).query(pn)[0] > TOL), qn


def _seno_minimo(p: np.ndarray, quads: np.ndarray) -> np.ndarray:
    xy = p[quads]
    v = np.roll(xy, -1, axis=1) - xy
    w = -np.roll(v, 1, axis=1)
    return ((v[..., 0] * w[..., 1] - v[..., 1] * w[..., 0])
            / (np.linalg.norm(v, axis=2) * np.linalg.norm(w, axis=2))).min(axis=1)


def _suavizar(p: np.ndarray, quads: np.ndarray, livre: np.ndarray, vezes: int = 12) -> np.ndarray:
    """Cada nó interno vai para o centro dos vizinhos, com o recuo de quem piora o pior ângulo dos seus elementos."""
    ar = np.unique(np.sort(np.concatenate([quads[:, [k, (k + 1) % 4]] for k in range(4)]), axis=1), axis=0)
    grau = np.bincount(ar.ravel(), minlength=len(p)).astype(float)
    limite = np.full(len(p), np.inf)
    np.minimum.at(limite, quads.ravel(), np.repeat(_seno_minimo(p, quads), 4))
    for _ in range(vezes):
        soma = np.zeros_like(p)
        np.add.at(soma, ar[:, 0], p[ar[:, 1]])
        np.add.at(soma, ar[:, 1], p[ar[:, 0]])
        novo = np.where(livre[:, None], soma / grau[:, None], p)
        for _k in range(6):
            pior = np.full(len(p), np.inf)
            np.minimum.at(pior, quads.ravel(), np.repeat(_seno_minimo(novo, quads), 4))
            volta = livre & (pior < np.minimum(limite, 0.5)) & np.any(novo != p, axis=1)
            if not volta.any():
                break
            novo[volta] = p[volta]
        else:
            return p
        p = novo
    return p


def _mais_perto(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    from scipy.spatial import cKDTree
    return cKDTree(p).query(q)[1]


def _indices_unicos(p: np.ndarray) -> np.ndarray:
    from scipy.spatial import cKDTree
    pares = cKDTree(p).query_pairs(TOL, output_type="ndarray")
    fica = np.ones(len(p), bool)
    if len(pares):
        fica[pares.max(axis=1)] = False
    return np.flatnonzero(fica)


def _quadrangular(p: np.ndarray, tri: np.ndarray, travadas: set):
    """Junta os triângulos aos pares (o melhor quadrilátero primeiro, nunca através de uma linha travada) e subdivide."""
    dono: dict[tuple[int, int], int] = {}
    for k, t in enumerate(tri):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            dono[(int(a), int(b))] = k
    candidatos = []
    for (a, b), k in dono.items():
        m = dono.get((b, a))
        if m is None or m < k or (a, b) in travadas:
            continue
        c = int(next(v for v in tri[k] if v not in (a, b)))
        d = int(next(v for v in tri[m] if v not in (a, b)))
        q = (c, a, d, b)                                         # anti-horário: c-a-b é o de k, a-d-b o de m
        xy = p[list(q)]
        v = np.roll(xy, -1, axis=0) - xy
        w = -np.roll(v, 1, axis=0)
        sen = v[:, 0] * w[:, 1] - v[:, 1] * w[:, 0]
        if sen.min() <= 0:
            continue
        cos = np.abs(np.einsum("ij,ij->i", v, w)) / (np.linalg.norm(v, axis=1) * np.linalg.norm(w, axis=1))
        if cos.max() < 0.82:                                     # ângulos entre ~35° e 145°
            candidatos.append((float(cos.max()), k, m, q))
    candidatos.sort(key=lambda c: c[:3])
    usado = np.zeros(len(tri), bool)
    polig = []
    for _c, k, m, q in candidatos:
        if not (usado[k] or usado[m]):
            usado[k] = usado[m] = True
            polig.append(q)
    polig += [tuple(int(v) for v in t) for t in tri[~usado]]
    nos = [tuple(x) for x in p]
    meios: dict[tuple[int, int], int] = {}

    def meio(a, b):
        ch = (min(a, b), max(a, b))
        if ch not in meios:
            meios[ch] = len(nos)
            nos.append(tuple((p[a] + p[b]) / 2))
        return meios[ch]
    quads = []
    for q in polig:
        c = len(nos)
        nos.append(tuple(p[list(q)].mean(axis=0)))
        n = len(q)
        for k in range(n):
            quads.append((q[k], meio(q[k], q[(k + 1) % n]), c, meio(q[k - 1], q[k])))
    return np.array(nos), np.array(quads, int)


def _malha_grande() -> ModeloInvalido:
    return ModeloInvalido(f"malha com mais de {MAXIMO_ELEMENTOS} elementos; aumente o tamanho do elemento")


# ------------------------------------------------------------------------------------------------ o modelo inteiro
def gerar(m: Modelo) -> MalhaGerada:
    if m.solidos:
        from estructo.mef import malha_solidos as ms
        return ms.gerar(m)
    h = float(m.malha.tamanho)
    if not h > 0 or m.malha.divisoes_barra < 1:
        raise ModeloInvalido("o tamanho do elemento e as divisões da barra têm de ser positivos")
    if not m.barras and not any(not a.abertura for a in m.areas):
        raise ModeloInvalido("o modelo não tem barra nem área")
    xyz = {p.id: np.array(p.xyz, float) for p in m.pontos}
    avisos: list[str] = []
    faces = [_Face(a, np.array([xyz[k] for k in a.pontos])) for a in m.areas if not a.abertura]
    for a in m.areas:
        if a.abertura:
            cont = np.array([xyz[k] for k in a.pontos])
            donas = 0
            for f in faces:
                if f.no_plano(cont).all():
                    q = f.local(cont)
                    perto = np.zeros(len(q), bool)
                    for s in zip(f.contorno, np.roll(f.contorno, -1, axis=0)):
                        perto |= _dist(q, *s) <= TOL
                    if (_dentro(q, f.contorno) | perto).all() and _dentro(q.mean(axis=0)[None], f.contorno)[0]:
                        f.furos.append(q if _area2(q) > 0 else q[::-1])
                        donas += 1
            if not donas:
                avisos.append(f"A abertura {a.id} não está inteira dentro de nenhuma área do mesmo plano e foi ignorada.")
    # o que fica dentro de cada face: barras, bordas de outras áreas, linhas de carga e de vínculo, pontos
    linhas = [(xyz[b.i], xyz[b.j]) for b in m.barras]
    linhas += [(xyz[c.a], xyz[c.b]) for c in (*m.cargas_linha, *m.vinculos_linha, *(h for h in m.hidrostaticas if h.a))
               if c.a != c.b]
    linhas += [(xyz[i], xyz[j]) for a in m.areas if not a.abertura for i, j in zip(a.pontos, a.pontos[1:] + a.pontos[:1])]
    obrig = _Obrigatorios()
    for p in m.pontos:
        obrig.incluir(p.xyz)
    niveis = _niveis_na_linha(m, xyz)
    for p in niveis:
        obrig.incluir(p)
    for f in faces:
        for a, b in linhas + _niveis_na_area(m, f):
            if f.no_plano(np.array([a, b])).all():
                for s in _recortar(f, *f.local(np.array([a, b]))):
                    f.linhas.append(s)
                    for q in f.global_(np.array(s)):
                        obrig.incluir(q)
        f.linhas = _sem_repetir(f.linhas)
        for q in _cruzamentos(f.linhas):
            obrig.incluir(f.global_(q)[0])
        todos = np.array(list(xyz.values()))
        k = f.no_plano(todos)
        if k.any():
            q = f.local(todos[k])
            f.pontos = list(q[f.dentro(q)])
    direcoes = {id(f): f.direcao_ortogonal() for f in faces}
    # as linhas das grades ortogonais chegam às bordas das vizinhas: laço até não surgir ponto novo
    for _ in range(50):
        antes = len(obrig.p)
        for f in faces:
            r = direcoes[id(f)]
            if r is None:
                continue
            us, vs = _coordenadas(f, r, obrig.matriz())
            for a, b in f.segmentos():
                wa, wb = r @ a, r @ b
                k = 0 if abs(wb[0] - wa[0]) > TOL else 1
                for c in (us, vs)[k]:
                    if min(wa[k], wb[k]) - TOL <= c <= max(wa[k], wb[k]) + TOL:
                        w = wa.copy()
                        w[k] = c
                        obrig.incluir(f.global_(w @ r)[0])
        if len(obrig.p) == antes:
            break
        if len(obrig.p) > MAXIMO_ELEMENTOS:
            raise _malha_grande()
    todos = obrig.matriz()
    nos, quads, dono, eixos = [], [], [], {}
    base = 0
    for f in faces:
        eixos[f.id] = f.eixos
        r = direcoes[id(f)]
        if r is not None:
            pn, qn = _grade_ortogonal(f, r, *_coordenadas(f, r, todos), h)
        else:
            segs, lados = [], []
            for a, b in f.segmentos():
                ga, gb = f.global_(np.array([a, b]))
                t = _dividir(obrig.no_segmento(todos, ga, gb), float(np.linalg.norm(gb - ga)), h)
                segs.append(a + t[:, None] * (b - a))
                lados.append(len(t))
            if (len(f.contorno) == 4 and not f.furos and not f.linhas and not f.pontos and _convexo(f.contorno)
                    and lados[0] == lados[2] and lados[1] == lados[3]):
                pn, qn = _transfinita(segs)
            else:
                pn, qn = _livre(f, segs, np.array(f.pontos).reshape(-1, 2), h)
        if len(qn) == 0:
            raise ModeloInvalido(f"{f.nome}: as aberturas tiraram a área toda")
        nos.append(f.global_(pn))
        quads.append(qn + base)
        dono.append(np.full(len(qn), f.id))
        base += len(pn)
    if sum(len(q) for q in quads) > MAXIMO_ELEMENTOS:
        raise _malha_grande()
    # nós comuns: os pontos do modelo primeiro (a posição exata deles), depois os das faces
    ids = [p.id for p in m.pontos]
    todos_nos = np.concatenate([np.array([xyz[k] for k in ids] + niveis).reshape(-1, 3), *nos])
    unicos, inverso = _juntar(todos_nos)
    q = inverso[np.concatenate(quads) + len(ids) + len(niveis)] if quads else np.zeros((0, 4), int)
    g = MalhaGerada(unicos, q, np.concatenate(dono) if dono else np.zeros(0, int), [],
                    {k: int(inverso[n]) for n, k in enumerate(ids)}, eixos, avisos)
    _dividir_barras(m, xyz, g)
    return _sem_nos_soltos(m, g)


def _niveis_na_linha(m: Modelo, xyz) -> list[np.ndarray]:
    """Onde o nível da água corta cada linha com pressão hidrostática: ali a carga deixa de ser linear, e a malha tem um nó."""
    saida = []
    for c in m.hidrostaticas:
        if c.a and c.a in xyz and c.b in xyz:
            a, b = xyz[c.a], xyz[c.b]
            if min(a[2], b[2]) + TOL < c.nivel < max(a[2], b[2]) - TOL:
                saida.append(a + (c.nivel - a[2]) / (b[2] - a[2]) * (b - a))
    return saida


def _niveis_na_area(m: Modelo, f: _Face) -> list[tuple[np.ndarray, np.ndarray]]:
    """A linha do nível da água na área, de borda a borda."""
    saida = []
    p = f.global_(f.contorno)
    for c in m.hidrostaticas:
        if c.area == f.id and p[:, 2].min() + TOL < c.nivel < p[:, 2].max() - TOL:
            n = f.eixos[2]
            d = np.cross(n, (0.0, 0.0, 1.0))
            d /= np.linalg.norm(d)
            sobe = np.cross(d, n)                                # no plano da área, perpendicular ao nível
            o = p[0] + (c.nivel - p[0, 2]) / sobe[2] * sobe
            t = (p - o) @ d
            folga = np.ptp(t) * 0.1
            saida.append((o + (t.min() - folga) * d, o + (t.max() + folga) * d))
    return saida


def _recortar(f: _Face, a: np.ndarray, b: np.ndarray):
    """Trechos do segmento que passam por dentro do concreto da face (não os que correm sobre a borda)."""
    d = b - a
    L = float(np.linalg.norm(d))
    ts = [0.0, 1.0]
    bordas = [s for pol in (f.contorno, *f.furos) for s in zip(pol, np.roll(pol, -1, axis=0))]
    for c, e in bordas:
        g = e - c
        det = d[0] * -g[1] + d[1] * g[0]
        if abs(det) > 1e-12 * L * np.linalg.norm(g):
            r = c - a
            t = (r[0] * -g[1] + r[1] * g[0]) / det
            u = (d[0] * r[1] - d[1] * r[0]) / det
            if -1e-9 <= u <= 1 + 1e-9 and 0 < t < 1:
                ts.append(float(t))
        else:
            for q in (c, e):
                t = float((q - a) @ d) / L ** 2
                if 0 < t < 1 and np.linalg.norm(a + t * d - q) <= TOL:
                    ts.append(t)
    ts = sorted(ts)
    saida = []
    for t0, t1 in zip(ts[:-1], ts[1:]):
        if (t1 - t0) * L <= TOL:
            continue
        meio = a + (t0 + t1) / 2 * d
        if f.dentro(meio[None])[0] and min(_dist(meio[None], *s)[0] for s in bordas) > TOL:
            if saida and np.linalg.norm(saida[-1][1] - (a + t0 * d)) <= TOL:
                saida[-1] = (saida[-1][0], a + t1 * d)
            else:
                saida.append((a + t0 * d, a + t1 * d))
    return saida


def _sem_repetir(linhas):
    """Linhas internas sem repetição; as colineares que se sobrepõem são quebradas nas pontas umas das outras."""
    vistos, saida = set(), []
    pontas = [p for s in linhas for p in s]
    for a, b in linhas:
        d, L = b - a, float(np.linalg.norm(b - a))
        ts = [0.0, 1.0]
        for p in pontas:
            t = float((p - a) @ d) / L ** 2
            if TOL / L < t < 1 - TOL / L and np.linalg.norm(a + t * d - p) <= TOL:
                ts.append(t)
        ts = sorted(ts)
        for t0, t1 in zip(ts[:-1], ts[1:]):
            if (t1 - t0) * L <= TOL:
                continue
            p, q = a + t0 * d, a + t1 * d
            ch = frozenset((tuple(np.round(p / TOL / 4).astype(int)), tuple(np.round(q / TOL / 4).astype(int))))
            if ch not in vistos:
                vistos.add(ch)
                saida.append((p, q))
    return saida


def _cruzamentos(linhas):
    saida = []
    for k, (a, b) in enumerate(linhas):
        for c, e in linhas[k + 1:]:
            d, g = b - a, e - c
            det = d[0] * -g[1] + d[1] * g[0]
            if abs(det) > 1e-12 * np.linalg.norm(d) * np.linalg.norm(g):
                r = c - a
                t, u = (r[0] * -g[1] + r[1] * g[0]) / det, (d[0] * r[1] - d[1] * r[0]) / det
                if 0 <= t <= 1 and 0 <= u <= 1:
                    saida.append(a + t * d)
    return saida


def _convexo(p: np.ndarray) -> bool:
    v = np.roll(p, -1, axis=0) - p
    w = np.roll(v, -1, axis=0)
    return bool((v[:, 0] * w[:, 1] - v[:, 1] * w[:, 0] > 1e-9).all())


def _juntar(p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Nós a menos de TOL viram o de menor índice."""
    from scipy.spatial import cKDTree
    rep = np.arange(len(p))
    pares = cKDTree(p).query_pairs(2 * TOL, output_type="ndarray")
    for a, b in pares[np.lexsort((pares[:, 1], pares[:, 0]))] if len(pares) else ():
        ra, rb = rep[a], rep[b]
        if ra != rb:
            rep[rep == max(ra, rb)] = min(ra, rb)
    usados, inverso = np.unique(rep, return_inverse=True)
    return p[usados], inverso


def _dividir_barras(m: Modelo, xyz, g: MalhaGerada) -> None:
    novos = []
    n = len(g.nos)
    for b in m.barras:
        a, c = xyz[b.i], xyz[b.j]
        L = float(np.linalg.norm(c - a))
        if L <= TOL:
            raise ModeloInvalido(f"Barra {b.id}: comprimento nulo")
        ks = g.nos_no_segmento(a, c)
        s = (g.nos[ks] - a) @ (c - a) / L
        alvo = L / max(m.malha.divisoes_barra, TRECHOS_P_DELTA if m.p_delta else 1)
        seq: list[tuple[int, float]] = [(int(ks[0]), float(s[0]))]
        for k, sk in zip(ks[1:], s[1:]):
            s0 = seq[-1][1]
            for r in range(1, math.ceil((sk - s0) / alvo - 1e-6)):
                q = math.ceil((sk - s0) / alvo - 1e-6)
                si = s0 + (sk - s0) * r / q
                novos.append(a + (c - a) * si / L)
                seq.append((n + len(novos) - 1, si))
            seq.append((int(k), float(sk)))
        g.trechos += [TrechoBarra(b.id, i, j, s0, s1) for (i, s0), (j, s1) in zip(seq[:-1], seq[1:])]
    if novos:
        g.nos = np.concatenate([g.nos, np.array(novos)])


def _sem_nos_soltos(m: Modelo, g: MalhaGerada) -> MalhaGerada:
    """Pontos do modelo que não tocam barra nem área saem da malha, com aviso (carga neles é erro)."""
    usado = np.zeros(len(g.nos), bool)
    usado[g.quads.ravel()] = True
    usado[g.hexas.ravel()] = True
    for t in g.trechos:
        usado[[t.i, t.j]] = True
    if usado.all():
        return g
    soltos = [k for k, n in g.no_do_ponto.items() if not usado[n]]
    carregado = {c.ponto for c in m.cargas_ponto} & set(soltos)
    if carregado:
        raise ModeloInvalido(f"há carga no ponto {min(carregado)}, que não toca nenhuma barra nem área")
    if soltos:
        g.avisos.append("Pontos fora da estrutura, ignorados: " + ", ".join(map(str, soltos)) + ".")
    novo = np.cumsum(usado) - 1
    g.nos = g.nos[usado]
    g.quads, g.hexas = novo[g.quads], novo[g.hexas]
    for t in g.trechos:
        t.i, t.j = int(novo[t.i]), int(novo[t.j])
    g.no_do_ponto = {k: int(novo[n]) for k, n in g.no_do_ponto.items() if usado[n]}
    return g
