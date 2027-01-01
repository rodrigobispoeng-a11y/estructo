"""As linhas em que as peças se encontram na perspectiva: a interseção das faces de dois corpos, como a da chapa que entra no rasgo do tubo, e o raio de
fora dos perfis dobrados no lugar do canto vivo (AS.2z2). Sem Qt."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from estructo.geometria import vista_de_solidos as vs

PARALELAS = 1e-4                             # seno do ângulo: as faces encostadas uma na outra não têm linha de encontro
NA_FACE = 0.1                                # mm: da aresta desenhada à das faces
CURTA = 0.05                                 # mm


def interseccoes(corpos) -> list[tuple[vs.Corpo, np.ndarray]]:
    """[(o corpo mais miúdo dos dois, segmentos (m, 2, 3))] de cada par de corpos que se atravessam ou se encostam."""
    saida, prontas = [], {}
    minimos, maximos = (np.array([c.caixa[k] for c in corpos]).reshape(-1, 3) for k in (0, 1))
    for j, b in enumerate(corpos):
        los, his = np.maximum(minimos[:j], b.caixa[0]) - NA_FACE, np.minimum(maximos[:j], b.caixa[1]) + NA_FACE
        for i in np.flatnonzero((los <= his).all(1)):
            a, lo, hi = corpos[i], los[i], his[i]
            da, db = (prontas.setdefault(id(c), _Faces(c)).na_caixa(lo, hi) for c in (a, b))
            segs = [s for fa in da for fb in db if (fa.lo <= fb.hi + NA_FACE).all() and (fb.lo <= fa.hi + NA_FACE).all() for s in _das_faces(fa, fb)]
            if segs:
                saida.append((min(a, b, key=lambda c: float(np.prod(c.caixa[1] - c.caixa[0] + 1.0))), np.array(segs)))
    return saida


class _Face:
    def __init__(self, aneis) -> None:
        self.aneis, self.n, self.p = aneis, vs.normal(aneis[0]), aneis[0][0]
        self.lo, self.hi = aneis[0].min(0), aneis[0].max(0)


class _Faces:
    def __init__(self, c: vs.Corpo) -> None:
        self.todas = [_Face([f, *c.vazios.get(k, ())]) for k, f in enumerate(c.faces) if len(f) >= 3]
        self.lo, self.hi = (np.array([getattr(f, q) for f in self.todas]).reshape(-1, 3) for q in ("lo", "hi"))

    def na_caixa(self, lo, hi) -> list[_Face]:
        return [self.todas[k] for k in np.flatnonzero((self.lo <= hi).all(1) & (self.hi >= lo).all(1))]


def _das_faces(a: _Face, b: _Face) -> list[tuple[np.ndarray, np.ndarray]]:
    d = vs.cruz(a.n, b.n)
    t = float(np.linalg.norm(d))
    if t < PARALELAS:
        return []
    d = d / t
    em_a, em_b = _trechos(a, b, d), _trechos(b, a, d)
    if not em_a or not em_b:
        return []
    # o ponto da reta comum mais perto de `a.p`
    o = a.p + vs.cruz(vs.cruz(a.n, b.n) / t, a.n) * (float((b.p - a.p) @ b.n) / float(vs.cruz(d, a.n) @ b.n))
    o = o - d * float(o @ d)
    return [(o + d * u, o + d * v) for a0, a1 in em_a for b0, b1 in em_b if (v := min(a1, b1)) - (u := max(a0, b0)) > CURTA]


def _trechos(f: _Face, plano: _Face, d) -> list[tuple[float, float]]:
    """[(de, até)] ao longo de `d`: por onde o plano passa dentro da face, fora dos vazios dela."""
    passa: list[float] = []
    for anel in f.aneis:
        h = (anel - plano.p) @ plano.n
        h = np.where(np.abs(h) < 1e-6, 1e-6, h)
        h1, prox = np.roll(h, -1), np.roll(anel, -1, 0)
        m = (h > 0) != (h1 > 0)
        if m.any():
            q = anel[m] + (prox[m] - anel[m]) * (h[m] / (h[m] - h1[m]))[:, None]
            passa += (q @ d).tolist()
    passa.sort()
    return list(zip(passa[::2], passa[1::2]))


def com_os_raios(c: vs.Corpo) -> vs.Corpo:
    """O perfil desenhado pelas linhas dos cantos vivos, com as da curva no lugar delas: o contorno que se vê de cada lado e onde ela encontra a parte reta.
    O canto vivo fica fora do aço, a um raio da curva."""
    if c.lisas is not None or c.concordancias is not None or not len(c.arestas) or not c.faces:
        return c
    quais = vs._quais_arestas(c.faces)
    if not quais[1]:
        return c
    _vivas, lisas = vs._arestas(c.faces, quais)
    return replace(c, arestas=c.arestas[_nas_faces(c)], lisas=lisas, concordancias=vs._concordancias(c.faces, quais[1]))


def _nas_faces(c: vs.Corpo) -> np.ndarray:
    """Quais arestas desenhadas passam por uma aresta das faces."""
    aneis = [*c.faces, *(a for v in c.vazios.values() for a in v)]
    a = np.concatenate(aneis)
    v = np.concatenate([np.roll(f, -1, 0) for f in aneis]) - a
    comp = np.maximum((v * v).sum(1), 1e-9)
    saida = []
    for m in c.arestas.mean(1):
        t = np.clip(((m - a) * v).sum(1) / comp, 0.0, 1.0)
        saida.append(float(np.linalg.norm(a + t[:, None] * v - m, axis=1).min()) < NA_FACE)
    return np.array(saida, bool)
