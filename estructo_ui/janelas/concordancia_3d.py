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
            larguras = tuple(float(np.abs((nos[nos_de[k]] - o) @ eixo).max()) for k, eixo in ((i, pj.normal), (j, pi.normal)))
            e = cc.encontro(i, j, sentidos(i, pj.normal), sentidos(j, pi.normal), raios[barra], outras, larguras)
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


def afinar(corpo, i: int, encontros, g, nos: np.ndarray, d: np.ndarray, n: int, recuo: np.ndarray) -> None:
    """MET.33b: a mesa do U laminado engrossa para a alma, e a borda livre dela e a das abas da cantoneira acabam em curva, por dentro. Só a
    face de dentro do corpo da chapa `i` muda; os `n` primeiros pontos dele são os de uma face, e os `n` seguintes, os da outra.
    `recuo`: (n, 3) quanto o desenho já andou cada um para a chapa parar na face das outras."""
    for e, ar in encontros:
        if i not in e.chapas:
            continue
        k = e.chapas.index(i)
        t = tuple(g.pecas[c].t for c in e.chapas)
        if e.inclina and i == e.chapas[0] < e.chapas[1]:     # a alma do U para na mesa, mais grossa ali que a nominal: cada face no nível dela
            na_linha = np.isin(corpo.no[:n], ar)
            for de, normal in ((0, g.pecas[i].normal), (n, -g.pecas[i].normal)):
                x = np.sign(normal @ e.dirs[1][0]) * t[0] / 2
                corpo.p[de:de + n][na_linha] += (e.face(1, x, t) - t[1] / 2) * e.dirs[0][0]
        arco = e.arco_da_ponta(k, t)
        if arco is None:
            continue
        ao_longo, dentro = e.dirs[k][0], e.dirs[1 - k][0]
        de = 0 if g.pecas[i].normal @ dentro > 0 else n                                          # onde começam os pontos da face de dentro
        no = corpo.no[de:de + n]
        x = (nos[no] - nos[ar[0, 0]]) @ ao_longo
        anda = recuo @ ao_longo
        de_lado = np.zeros_like(nos)
        de_lado[no] = recuo - np.outer(anda, ao_longo)

        def ponto(no: np.ndarray, ao: np.ndarray, h) -> np.ndarray:
            r = np.multiply.outer(ao, ao_longo) + np.multiply.outer(h, dentro) + de_lado[no]  # noqa: B023
            return nos[no] + d[no, :3] + r + np.cross(d[no, 3:], r)
        ate = np.minimum(x + anda, arco[0, 0])
        corpo.p[de:de + n] = ponto(no, ate - x, e.face(k, ate, t))
        # a borda livre: o arco sai da face de dentro e acaba na lateral, que passa a começar nele
        na_borda = np.zeros(len(corpo.p), bool)
        na_borda[de:de + n] = x > e.larguras[k] - 1e-6
        lado = np.flatnonzero(na_borda[corpo.linhas].all(axis=1))
        borda = corpo.linhas[lado]
        if not len(borda):
            continue
        quais, inv, vezes = np.unique(borda, return_inverse=True, return_counts=True)
        inv, pontas = inv.reshape(borda.shape), np.flatnonzero(vezes == 1)
        base = len(corpo.p)
        novos = [ponto(corpo.no[quais], np.full(len(quais), a - e.larguras[k]), np.full(len(quais), h)) for a, h in arco[1:]]
        idx = np.array([quais, *(base + j * len(quais) + np.arange(len(quais)) for j in range(len(novos)))])      # (pontos do arco, nós da borda)
        troca = dict(zip(quais.tolist(), idx[-1].tolist()))
        lateral = na_borda[corpo.faces].sum(axis=1) == 2
        lateral &= np.isin(corpo.faces, (quais + n) % (2 * n)).sum(axis=1) == 2                    # o quadrinho entre as duas faces, na borda
        corpo.faces[lateral] = np.vectorize(lambda v: troca.get(v, v))(corpo.faces[lateral])
        faces = [np.column_stack([a[inv], b[inv[:, ::-1]]]) for a, b in zip(idx, idx[1:])]
        fora = (quais[pontas] + n) % (2 * n)
        faces += [np.column_stack([fora, a[pontas], b[pontas], b[pontas]]) for a, b in zip(idx, idx[1:])]          # a tampa das duas pontas da barra
        corpo.p, corpo.no = np.concatenate([corpo.p, *novos]), np.concatenate([corpo.no, *[corpo.no[quais]] * len(novos)])
        corpo.faces = np.concatenate([corpo.faces, *faces])
        corpo.linhas = np.concatenate([np.delete(corpo.linhas, lado, axis=0), *(np.column_stack([a[pontas], b[pontas]]) for a, b in zip(idx, idx[1:]))])


def arredondar(corpo, i: int, encontros, g, nos: np.ndarray, d: np.ndarray, n: int) -> None:
    """Põe no corpo da chapa `i` as curvas que são dela e tira das linhas do contorno o que fica por dentro do perfil. Os `n` primeiros pontos
    do corpo são os de uma face, e os `n` seguintes, os da outra."""
    t = [p.t for p in g.pecas]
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
        fecha = e.quina and i == max(e.chapas)               # na quina, a chapa que avança (`vista_ligacao._ate_a_face`): o canto de fora é dela
        if not e.dobra:
            na_linha = np.isin(corpo.no[da_malha], ar)
            for lado in (1.0, -1.0):
                da_face = (da_malha[:, 0] < n) == (lado > 0)                                               # as duas faces, antes dos pontos das curvas
                normal = lado * g.pecas[i].normal
                dentro = any(normal @ v > 0.5 for v in e.dirs[1 - k])
                if dentro:
                    fim = e.fim(k, tt)
                else:
                    fim = (-1 if fecha else 1) * tt[1 - k] / 2 if e.quina else 0.0
                h = e.face(k, fim, tt) if dentro and e.quina else tt[k] / 2
                for m in np.flatnonzero(da_face & (na_linha.sum(axis=1) == 1)):
                    c = int(np.argmax(na_linha[m]))
                    de, ate = corpo.no[da_malha[m, [c, 1 - c]]]
                    v = max(e.dirs[k], key=lambda v: (nos[ate] - nos[de]) @ v)  # noqa: B023
                    corpo.linhas[m, c] = ponto(np.array([de]), fim * v + normal * h)[0]
            fica &= ~na_linha.all(axis=1)
        no, inv, vezes = np.unique(ar, return_inverse=True, return_counts=True)
        inv = inv.reshape(ar.shape)
        pontas = np.flatnonzero(vezes == 1)
        if fecha and not e.dobra:
            fora, para_dentro = -tt[1 - k] / 2 * e.dirs[k][0], e.dirs[1 - k][0]
            canto = ponto(no, fora - tt[k] / 2 * para_dentro)
            linhas += [canto[inv], np.column_stack([canto[pontas], ponto(no[pontas], fora + e.face(k, -tt[1 - k] / 2, tt) * para_dentro)])]
        if k:
            continue
        for dy in e.dirs[0]:
            for dx in e.dirs[1]:
                cel = e.celulas(tt, canto=False)
                if not cel:
                    continue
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
                        if e.raio and _na_curva(pts[a], pts[b], e, tt):
                            linhas.append(np.column_stack([idx[a][pontas], idx[b][pontas]]))
    corpo.linhas = corpo.linhas[fica]
    if novos:
        corpo.p, corpo.no = np.concatenate([corpo.p, *novos]), np.concatenate([corpo.no, *dos_nos])
        corpo.faces, corpo.linhas = np.concatenate([corpo.faces, *faces]), np.concatenate([corpo.linhas, *linhas])


def _na_curva(a, b, e: cc.Encontro, t: tuple[float, float]) -> bool:
    """Os dois pontos no arco de dentro ou no de fora da dobra."""
    centro = e.centro(t)
    ra, rb = np.linalg.norm(a - centro), np.linalg.norm(b - centro)
    return abs(ra - rb) < 1e-7 and any(abs(ra - r) < 1e-7 for r in (e.raio, e.raio + t[0]))
