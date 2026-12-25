"""MET.33: as curvas entre a alma e a mesa no 3D da ligação metálica. A malha é de chapas planas pelo plano médio; aqui cada encontro de duas chapas
da mesma barra ganha o raio do perfil, no corpo da alma, e por isso com a cor, o clique e a deformada dela."""
from __future__ import annotations

from collections import defaultdict
from itertools import combinations

import numpy as np

from estructo.aco import concordancia as cc


def achar(g, nos: np.ndarray, quads: np.ndarray, peca: np.ndarray) -> list[tuple[cc.Encontro, np.ndarray]]:
    """[(encontro, trechos (k, 2) de nós na linha dele)] das barras de `g.raios`."""
    raios, das_barras = getattr(g, "raios", {}), defaultdict(list)
    for i, p in enumerate(g.pecas):
        if getattr(p, "barra", "") in raios:
            das_barras[p.barra].append(i)
    saida = []
    for barra, chapas in das_barras.items():
        nos_de = {i: np.unique(quads[peca == i]) for i in chapas}
        for i, j in combinations(chapas, 2):
            pi, pj = g.pecas[i], g.pecas[j]
            if abs(pi.normal @ pj.normal) > 0.01:
                continue
            comum = np.intersect1d(nos_de[i], nos_de[j], assume_unique=True)
            if len(comum) < 2:
                continue
            q = quads[peca == i]
            ar = np.unique(np.sort(np.concatenate([q[:, [k, (k + 1) % 4]] for k in range(4)]), axis=1), axis=0)
            ar = ar[(ar[:, 0] != ar[:, 1]) & np.isin(ar, comum).all(axis=1)]
            if not len(ar):
                continue
            o = nos[ar[0, 0]]

            def sentidos(k: int, eixo: np.ndarray) -> list[np.ndarray]:
                s = (nos[nos_de[k]] - o) @ eixo  # noqa: B023
                return [v * eixo for v, tem in ((1.0, s.max() > 1e-6), (-1.0, s.min() < -1e-6)) if tem]
            outras = any(np.isin(ar[0], nos_de[k]).all() for k in chapas if k not in (i, j))
            e = cc.encontro(i, j, sentidos(i, pj.normal), sentidos(j, pi.normal), raios[barra], outras)
            if e is not None:
                saida.append((e, ar))
    return saida


def recuar(encontros, i: int, no: np.ndarray, t: list[float]) -> np.ndarray:
    """(n, 3) quanto cada nó da chapa `i` anda no desenho para a dobra caber."""
    r = np.zeros((len(no), 3))
    for e, ar in encontros:
        if e.dobra and i in e.chapas:
            k = e.chapas.index(i)
            r[np.isin(no, ar)] += e.recuo(k, (t[e.chapas[0]], t[e.chapas[1]])) * e.dirs[k][0]
    return r


def arredondar(corpo, i: int, encontros, g, nos: np.ndarray, d: np.ndarray) -> None:
    """Põe no corpo da chapa `i` as curvas que são dela e tira das linhas do contorno o que fica por dentro do perfil."""
    t = [p.t for p in g.pecas]
    n = len(corpo.p) // 2
    novos, dos_nos, faces, linhas, total = [], [], [], [], len(corpo.p)
    da_malha, fica = corpo.linhas.copy(), np.ones(len(corpo.linhas), bool)

    def ponto(no: np.ndarray, h: np.ndarray) -> np.ndarray:
        """Índices dos pontos novos: cada nó mais o afastamento `h`, com o giro dele."""
        nonlocal total
        novos.append(nos[no] + d[no, :3] + h + np.cross(d[no, 3:], np.broadcast_to(h, (len(no), 3))))
        dos_nos.append(no)
        total += len(no)
        return np.arange(total - len(no), total)
    for e, ar in encontros:
        if i not in e.chapas:
            continue
        k, tt = e.chapas.index(i), (t[e.chapas[0]], t[e.chapas[1]])
        if not e.dobra:
            na_linha = np.isin(corpo.no[da_malha], ar)
            for lado in (1.0, -1.0):
                da_face = (da_malha[:, 0] < n) == (lado > 0)
                normal = lado * g.pecas[i].normal
                dentro = any(normal @ v > 0.5 for v in e.dirs[1 - k])
                fim = tt[1 - k] / 2 + e.raio if dentro else -tt[1 - k] / 2 if e.quina else 0.0
                for m in np.flatnonzero(da_face & (na_linha.sum(axis=1) == 1)):
                    c = int(np.argmax(na_linha[m]))
                    de, ate = corpo.no[da_malha[m, [c, 1 - c]]]
                    v = max(e.dirs[k], key=lambda v: (nos[ate] - nos[de]) @ v)  # noqa: B023
                    corpo.linhas[m, c] = ponto(np.array([de]), fim * v + normal * tt[k] / 2)[0]
            fica &= ~na_linha.all(axis=1)
        if k:
            continue
        no, inv, vezes = np.unique(ar, return_inverse=True, return_counts=True)
        inv = inv.reshape(ar.shape)
        pontas = np.flatnonzero(vezes == 1)
        for dy in e.dirs[0]:
            for dx in e.dirs[1]:
                cel = cc.celulas(e.raio, e.dobra, *tt, e.quina)
                pts, qual = np.unique(np.round(np.concatenate(cel), 9), axis=0, return_inverse=True)
                qual, onde = qual.reshape(-1), 0
                idx = np.array([ponto(no, x * dx + y * dy) for x, y in pts])                              # (pontos da seção, nós)
                lados = defaultdict(int)
                for c in cel:
                    q = qual[onde:onde + len(c)]
                    onde += len(c)
                    for a, b in zip(q, np.roll(q, -1)):
                        lados[min(a, b), max(a, b)] += 1
                    faces.append(idx[np.resize(q, 4) if len(q) == 4 else [q[0], q[1], q[2], q[2]]][:, pontas].T)
                for (a, b), quantos in lados.items():
                    if quantos == 1:
                        faces.append(np.column_stack([idx[a][inv], idx[b][inv[:, ::-1]]]))
                        if e.raio and _na_curva(pts[a], pts[b], e, tt) or e.quina and not e.dobra and min(pts[a].min(), pts[b].min()) < -1e-9 \
                                and _por_fora(pts[a], pts[b], tt):
                            linhas.append(np.column_stack([idx[a][pontas], idx[b][pontas]]))
                if e.quina and not e.dobra:                                                               # a aresta do canto de fora
                    linhas.append(idx[int(np.argmin(pts.sum(axis=1)))][inv])
    corpo.linhas = corpo.linhas[fica]
    if novos:
        corpo.p, corpo.no = np.concatenate([corpo.p, *novos]), np.concatenate([corpo.no, *dos_nos])
        corpo.faces, corpo.linhas = np.concatenate([corpo.faces, *faces]), np.concatenate([corpo.linhas, *linhas])


def _na_curva(a, b, e: cc.Encontro, t: tuple[float, float]) -> bool:
    """Os dois pontos no arco de dentro ou no de fora da dobra."""
    centro = np.array(t) / 2 + e.raio
    ra, rb = np.linalg.norm(a - centro), np.linalg.norm(b - centro)
    return abs(ra - rb) < 1e-7 and any(abs(ra - r) < 1e-7 for r in (e.raio, e.raio + t[0]))


def _por_fora(a, b, t: tuple[float, float]) -> bool:
    return any(abs(a[k] + t[k] / 2) < 1e-7 and abs(b[k] + t[k] / 2) < 1e-7 for k in (0, 1))
