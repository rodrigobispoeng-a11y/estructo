"""Linhas ocultas exatas de corpos de faces planas (MET.22d). Sem Qt.

Cada aresta se compara com os triângulos das faces que caem sobre ela no papel. Dentro de um triângulo a aresta é encoberta entre dois valores do
parâmetro dela: três lados e a profundidade, todos lineares. O que sobra da união desses trechos é o que se vê, sem depender de resolução.
"""
from __future__ import annotations

import numpy as np

DESVIO = 0.05                                # mm: o canto que entra menos do que isto não faz a face côncava
PARES = 1_000_000                            # por vez, para a memória


def triangulos(faces, vazios=None) -> np.ndarray:
    """(n, 3, 3): as faces planas divididas; a côncava pela triangulação que respeita o contorno. `vazios`: {índice da face: [contornos
    vazados nela]}."""
    por_lados: dict[int, list] = {}
    furadas = []
    for k, f in enumerate(faces):
        if vazios and k in vazios:
            furadas.append((np.asarray(f, float), vazios[k]))
        elif len(f) >= 3:
            por_lados.setdefault(len(f), []).append(f)
    saida, concavas = [], []
    for n, fs in por_lados.items():
        p = np.asarray(fs, float)
        nn = np.cross(p - p[:, :1], np.roll(p, -1, 1) - p[:, :1]).sum(1)
        t = np.linalg.norm(nn, axis=1, keepdims=True)
        bons = t[:, 0] > 1e-6
        p, nn = p[bons], nn[bons] / t[bons]
        if n == 3:
            saida.append(p)
            continue
        e = np.roll(p, -1, 1) - p
        giro = (np.cross(np.roll(e, 1, 1), e) * nn[:, None]).sum(2)
        lado = np.linalg.norm(e, axis=2)
        convexa = (giro >= -DESVIO * np.maximum(lado, np.roll(lado, 1, 1))).all(1)
        q = p[convexa]
        saida += [np.stack([q[:, 0], q[:, k], q[:, k + 1]], 1) for k in range(1, n - 1)]
        concavas += [(q, v, ()) for q, v in zip(p[~convexa], nn[~convexa])]
    for f, aneis in furadas:
        v = np.cross(f - f[0], np.roll(f, -1, 0) - f[0]).sum(0)
        if np.linalg.norm(v) > 1e-6:
            concavas.append((f, v / np.linalg.norm(v), aneis))
    if concavas:
        saida += _concavas(concavas)
    return np.concatenate(saida) if saida else np.zeros((0, 3, 3))


def _concavas(itens) -> list:
    import shapely
    planos, polis = [], []
    for p, n, aneis in itens:
        x = np.cross(n, (0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0))
        x /= np.linalg.norm(x)
        y = np.cross(n, x)
        planos.append((p[0], x, y))
        plano = lambda q, o=p[0], x=x, y=y: np.column_stack([(q - o) @ x, (q - o) @ y])                    # noqa: E731
        polis.append(shapely.Polygon(plano(p), [plano(np.asarray(a, float)) for a in aneis]))
    polis = np.array(polis, object)
    ruins = ~shapely.is_valid(polis)
    polis[ruins] = shapely.buffer(polis[ruins], 0)
    partes, dono = shapely.get_parts(shapely.constrained_delaunay_triangles(polis), return_index=True)
    c, de = shapely.get_coordinates(partes, return_index=True)
    c = c.reshape(-1, 4, 2)[:, :3] if len(c) else np.zeros((0, 3, 2))
    o, x, y = (np.array([q[k] for q in planos])[dono] for k in range(3))
    return [o[:, None] + c[..., :1] * x[:, None] + c[..., 1:] * y[:, None]]


def visiveis(segs: np.ndarray, tris: np.ndarray, folga: float = 0.5) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(índice do segmento, de, até): os trechos que se veem, em frações do segmento. x e y são o papel e z cresce para o observador; o que está a
    menos de `folga` (mm) atrás de uma face ainda se vê, como a aresta na própria face."""
    m = len(segs)
    s, u, v = np.arange(m), np.zeros(m), np.ones(m)
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    maior = np.maximum(np.ptp(tris[..., 0], axis=1), np.ptp(tris[..., 1], axis=1))
    fica = np.abs(area) > 2e-3 * np.maximum(maior, 1e-9)                    # de perfil não esconde nada
    tris, area = tris[fica], area[fica]
    tris = np.where(area[:, None, None] < 0, tris[:, ::-1], tris)
    # primeiro os maiores: o que eles escondem não se compara com os miúdos
    ordem = np.argsort(-np.abs(area), kind="stable")
    cortes = [0, *(k for k in (len(tris) // 20, len(tris) // 4) if len(tris) > 2000), len(tris)]
    for k0, k1 in zip(cortes, cortes[1:]):
        if k1 <= k0 or not len(s):
            continue
        p, d = segs[s, 0], segs[s, 1] - segs[s, 0]
        pedaco = np.stack([p + d * u[:, None], p + d * v[:, None]], 1)
        i, f, g = _sobra(pedaco, tris[ordem[k0:k1]], folga)
        larg = v[i] - u[i]
        s, u, v = s[i], u[i] + larg * f, u[i] + larg * g
    return s, u, v


def _sobra(segs: np.ndarray, tris: np.ndarray, folga: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    m = len(segs)
    # lados: distância (mm) para dentro; por último a profundidade do plano menos a da aresta: z = gx x + gy y + g0
    d = (np.roll(tris, -1, 1) - tris)[..., :2]
    comp = np.maximum(np.linalg.norm(d, axis=2), 1e-12)
    lx, ly = -d[..., 1] / comp, d[..., 0] / comp
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    gx, gy = -n[:, 0] / n[:, 2], -n[:, 1] / n[:, 2]
    # a borda fecha a costura entre triângulos vizinhos; na face quase de perfil ela é menor, para não valer mais que a folga em profundidade
    borda = np.minimum(1e-3, 0.1 * folga / np.maximum(np.hypot(gx, gy), 1e-9))
    planos = [(lx[:, k], ly[:, k], -(lx[:, k] * tris[:, k, 0] + ly[:, k] * tris[:, k, 1]) + borda, False) for k in range(3)]
    planos.insert(0, (gx, gy, tris[:, 0, 2] - gx * tris[:, 0, 0] - gy * tris[:, 0, 1] - folga, True))
    frente, fundo = tris[..., 2].max(1) - folga, segs[..., 2].min(1)
    x0, y0, z0, x1, y1, z1 = (segs[:, k, e].copy() for k in (0, 1) for e in range(3))
    dono, ini, fim = [], [], []
    for s, t in _pares(segs[..., :2], tris[..., :2]):
        fica = np.flatnonzero(frente[t] > fundo[s])
        s, t = s[fica], t[fica]
        u0, u1 = np.zeros(len(s)), np.ones(len(s))
        for a, b, c, fundura in planos:
            at, bt, ct = a[t], b[t], c[t]
            f0 = at * x0[s] + bt * y0[s] + ct
            f1 = at * x1[s] + bt * y1[s] + ct
            if fundura:
                f0 -= z0[s]
                f1 -= z1[s]
            dentro0, dentro1 = f0 > 0, f1 > 0
            corta = np.flatnonzero(dentro0 != dentro1)
            if len(corta):
                r = f0[corta] / (f0[corta] - f1[corta])
                entra = dentro1[corta]
                u0[corta] = np.where(entra, np.maximum(u0[corta], r), u0[corta])
                u1[corta] = np.where(entra, u1[corta], np.minimum(u1[corta], r))
            vivo = np.flatnonzero((dentro0 | dentro1) & (u1 > u0))
            if len(vivo) < len(s):
                s, t, u0, u1 = s[vivo], t[vivo], u0[vivo], u1[vivo]
        dono.append(s)
        ini.append(u0)
        fim.append(u1)
    # o que sobra entre os trechos encobertos: um começo e um fim fictícios em cada segmento fecham as pontas
    todos, zeros, uns = np.arange(m), np.zeros(m), np.ones(m)
    s, u0, u1 = np.concatenate([*dono, todos, todos]), np.concatenate([*ini, zeros, uns]), np.concatenate([*fim, zeros, uns])
    ordem = np.lexsort((u0, s))
    s, u0, u1 = s[ordem], u0[ordem], u1[ordem]
    ate = np.maximum.accumulate(u1 + 2.0 * s) - 2.0 * s
    vao = (s[1:] == s[:-1]) & (u0[1:] > ate[:-1] + 1e-9)
    return s[1:][vao], ate[:-1][vao], u0[1:][vao]


def _faixas(ini, fim):
    """Os índices (dono, valor) de todos os inteiros de ini a fim, por dono."""
    n = np.maximum(fim - ini + 1, 0)
    dono = np.repeat(np.arange(len(n)), n)
    return dono, np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n) + ini[dono]


def _celulas(poli: np.ndarray, lo, q: float, nx: int):
    """(polígono, célula) das células que cada triângulo ou segmento toca, linha por linha da grade."""
    y = (poli[..., 1] - lo[1]) / q
    x = (poli[..., 0] - lo[0]) / q
    dono, j = _faixas(np.floor(y.min(1)).astype(np.int64), np.floor(y.max(1)).astype(np.int64))
    k = poli.shape[1]
    xa, ya = x[dono], y[dono]
    x0, x1 = np.full(len(dono), np.inf), np.full(len(dono), -np.inf)
    for e in range(k if k > 2 else 1):
        ax, ay, bx, by = xa[:, e], ya[:, e], xa[:, (e + 1) % k], ya[:, (e + 1) % k]
        dy = by - ay
        with np.errstate(divide="ignore", invalid="ignore"):
            t0, t1 = (j - ay) / dy, (j + 1 - ay) / dy
        reto = np.abs(dy) < 1e-12
        t0, t1 = np.where(reto, 0.0, np.minimum(t0, t1)), np.where(reto, 1.0, np.maximum(t0, t1))
        t0, t1 = np.maximum(t0, 0.0), np.minimum(t1, 1.0)
        bom = (t0 <= t1) & (np.minimum(ay, by) <= j + 1) & (np.maximum(ay, by) >= j)
        u, v = ax + (bx - ax) * t0, ax + (bx - ax) * t1
        x0 = np.where(bom, np.minimum(x0, np.minimum(u, v)), x0)
        x1 = np.where(bom, np.maximum(x1, np.maximum(u, v)), x1)
    bom = np.isfinite(x0)
    dono, j, x0, x1 = dono[bom], j[bom], x0[bom], x1[bom]
    i_dono, i = _faixas(np.floor(x0 - 1e-9).astype(np.int64), np.floor(x1 + 1e-9).astype(np.int64))
    return dono[i_dono], (j[i_dono] + 1) * nx + i + 1


def _pares(segs: np.ndarray, tris: np.ndarray):
    """Os pares (segmento, triângulo) que dividem uma célula de uma grade do papel, em lotes. O mesmo par pode vir mais de uma vez."""
    pts = np.concatenate([segs.reshape(-1, 2), tris.reshape(-1, 2)])
    lo, hi = pts.min(0), pts.max(0)
    lados = np.maximum(hi - lo, 1.0)
    q = float(np.sqrt(lados[0] * lados[1] / min(1_000_000, 4 * (len(segs) + len(tris)) + 16)))
    nx = int(lados[0] / q) + 4
    t, ct = _celulas(tris, lo, q, nx)
    s, cs = _celulas(segs, lo, q, nx)
    ordem = np.argsort(ct, kind="stable")
    t, ct = t[ordem], ct[ordem]
    a, b = np.searchsorted(ct, cs, "left"), np.searchsorted(ct, cs, "right")
    fica = b > a
    s, a, b = s[fica], a[fica], b[fica]
    soma = np.cumsum(b - a)
    k = 0
    while k < len(s):
        fim = max(k + 1, int(np.searchsorted(soma, (soma[k - 1] if k else 0) + PARES, "right")))
        dono, i = _faixas(a[k:fim], b[k:fim] - 1)
        yield s[k:fim][dono], t[i]
        k = fim
