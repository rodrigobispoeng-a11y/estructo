"""MF.9e: malha de hexaedros dos sólidos prismáticos. Sem Qt.

Todos os sólidos do modelo são prismas na mesma direção (bloco, pilar e estacas; viga com dente; base de máquina). A malha é uma só
em planta, com as linhas de todos os contornos, repetida em níveis comuns: sólidos que se encostam usam os mesmos nós.
"""
from __future__ import annotations

import numpy as np

from estructo.mef import malha as mm
from estructo.mef.modelo import BASE, LADO, PLACA, TOPO, Area, Modelo, ModeloInvalido, VinculoLinha

MAXIMO_SOLIDOS = 15000                                    # 20 s e 2,2 GB na fatoração; acima disso a malha é recusada
_FACES = np.array([(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])     # normal para fora


def faces_dos_elementos(hexas: np.ndarray) -> np.ndarray:
    """(6·k, 4): base, topo e os quatro lados de cada elemento, com a normal para fora."""
    return hexas[:, _FACES].reshape(-1, 4)


def pele(hexas: np.ndarray) -> np.ndarray:
    """Índices, em `faces_dos_elementos`, das faces de um elemento só."""
    f = np.sort(faces_dos_elementos(hexas), axis=1)
    if not len(f):
        return np.zeros(0, int)
    ordem = np.lexsort(f.T[::-1])
    s = f[ordem]
    igual = (s[1:] == s[:-1]).all(axis=1)
    return np.sort(ordem[~(np.r_[False, igual] | np.r_[igual, False])])


def _referencia(m: Modelo) -> tuple[np.ndarray, list]:
    """Eixos comuns (linhas: x e y em planta e a direção dos prismas) e, de cada sólido, (contorno e vazios em planta, z0, z1)."""
    prismas = [m.prisma(s) for s in m.solidos]
    r = mm.eixos_da_area(prismas[0][0])
    saida = []
    for s, (base, furos, d) in zip(m.solidos, prismas):
        if abs(s.altura) <= mm.TOL:
            raise ModeloInvalido(f"Sólido {s.id}: altura nula")
        if np.linalg.norm(np.cross(r[2], d)) > 1e-6 * np.linalg.norm(d):
            raise ModeloInvalido(f"Sólido {s.id}: os sólidos do modelo têm de ser extrudados na mesma direção; o {m.solidos[0].id} vai "
                                 "em outra")
        for f in furos:
            if np.abs((f - base[0]) @ r[2]).max() > mm.TOL:
                raise ModeloInvalido(f"Sólido {s.id}: o contorno de um vazio saiu do plano da base")
        z = sorted((float(base[0] @ r[2]), float((base[0] + d) @ r[2])))
        saida.append(([np.asarray(c) @ r[:2].T for c in (base, *furos)], *z))
    return r, saida


def _planta(m: Modelo, r: np.ndarray, prismas: list, h: float) -> mm.MalhaGerada:
    """A malha em planta, com as linhas de todos os contornos e os pontos do modelo que caem nos sólidos."""
    from shapely import LineString, Polygon, get_rings, set_precision, union_all
    uniao = set_precision(union_all([Polygon(c[0], c[1:]) for c, _a, _b in prismas]), 1e-6)
    p = Modelo(tipo=PLACA)
    p.malha.tamanho, p.malha.divisoes_barra = h, 1
    vertices = np.concatenate([c for cs, *_ in prismas for c in cs])

    def ponto(q) -> int:
        perto = np.linalg.norm(vertices - q, axis=1)                         # a posição exata, sem o arredondamento da união
        x, y = vertices[perto.argmin()] if perto.min() < 1e-5 else q
        return p.ponto_em((x, y, 0.0), 1e-5)

    for pol in getattr(uniao, "geoms", [uniao]):
        for k, anel in enumerate(get_rings(pol)):
            ids = list(dict.fromkeys(ponto(q) for q in np.array(anel.coords)[:-1]))
            p.areas.append(Area(len(p.areas) + 1, ids, "" if k else p.espessuras[0].nome, bool(k)))
    for cs, *_ in prismas:
        for c in cs:
            ids = [ponto(q) for q in c]
            p.vinculos_linha += [VinculoLinha(a, b, ()) for a, b in zip(ids, ids[1:] + ids[:1])]
    if abs(r[2, 2]) < 1e-9:                                                  # extrusão na horizontal: o nível da água é uma reta em planta
        x0, _y0, x1, _y1 = uniao.bounds
        for y in {h.nivel for h in m.hidrostaticas if h.solido}:
            corta = LineString([(x0 - 1, y), (x1 + 1, y)]).intersection(uniao)
            for t in getattr(corta, "geoms", [corta]):
                if t.length > 10 * mm.TOL:
                    p.vinculos_linha.append(VinculoLinha(*(ponto(np.array(t.coords[k])) for k in (0, -1)), ()))
    dentro = uniao.buffer(2 * mm.TOL)
    from shapely import points
    for q in {tuple(np.round(np.asarray(x.xyz) @ r[:2].T, 9)) for x in m.pontos}:
        if dentro.contains(points(*q)):
            ponto(np.array(q))
    try:
        return mm.gerar(p)
    except ModeloInvalido as erro:
        raise ModeloInvalido(str(erro).replace("Área", "Sólidos, contorno em planta").replace("área", "seção do sólido")) from erro


def _niveis(m: Modelo, r: np.ndarray, prismas: list, h: float) -> np.ndarray:
    z = {v for _c, a, b in prismas for v in (a, b)}
    lo, hi = min(z), max(z)
    z |= {float(np.asarray(p.xyz) @ r[2]) for p in m.pontos}
    if abs(r[2, 2]) > 1 - 1e-9:
        z |= {c.nivel * r[2, 2] for c in m.hidrostaticas if c.solido}
    z = np.array(sorted(v for v in z if lo - mm.TOL <= v <= hi + mm.TOL))
    z = z[np.r_[True, np.diff(z) > mm.TOL]]
    partes = [np.linspace(a, b, max(1, int(np.ceil((b - a) / h - 1e-6))) + 1)[:-1] for a, b in zip(z, z[1:])]
    return np.concatenate([*partes, z[-1:]])


def gerar(m: Modelo) -> mm.MalhaGerada:
    """A malha dos sólidos (`hexas`, `solido`) e das barras que se ligam neles."""
    from shapely import Polygon, contains_xy
    if any(not a.abertura for a in m.areas):
        raise ModeloInvalido("o modelo tem áreas e sólidos juntos, que não se ligam: extrude as áreas ou apague-as")
    h = float(m.malha.tamanho)
    r, prismas = _referencia(m)
    volume = sum((abs(mm._area2(c[0])) - sum(abs(mm._area2(f)) for f in c[1:])) * (b - a) for c, a, b in prismas)
    if not h > 0 or volume / h ** 3 > 1.5 * MAXIMO_SOLIDOS:
        raise _grande(volume / h ** 3 if h > 0 else 0)
    planta = _planta(m, r, prismas, h)
    z = _niveis(m, r, prismas, h)
    np_, centro = len(planta.nos), planta.nos[planta.quads].mean(axis=1)[:, :2]
    hexas, dono = [], []
    ocupado = np.zeros((len(planta.quads), len(z) - 1), int)
    for s, (c, z0, z1) in zip(m.solidos, prismas):
        q = np.flatnonzero(contains_xy(Polygon(c[0], c[1:]), centro[:, 0], centro[:, 1]))
        k = np.flatnonzero((z[:-1] >= z0 - mm.TOL) & (z[1:] <= z1 + mm.TOL))
        if ocupado[np.ix_(q, k)].any():
            outro = int(ocupado[np.ix_(q, k)].max())
            raise ModeloInvalido(f"os sólidos {outro} e {s.id} ocupam o mesmo espaço; recorte um deles")
        ocupado[np.ix_(q, k)] = s.id
        base = (planta.quads[q][:, None] + np_ * k[None, :, None]).reshape(-1, 4)
        hexas.append(np.concatenate([base, base + np_], axis=1))
        dono.append(np.full(len(base), s.id))
    hexas, dono = np.concatenate(hexas), np.concatenate(dono)
    if len(hexas) > MAXIMO_SOLIDOS:
        raise _grande(len(hexas))
    usados, inv = np.unique(hexas, return_inverse=True)
    local = np.column_stack([planta.nos[usados % np_, :2], z[usados // np_]])
    # os pontos do modelo primeiro, na posição exata deles
    ids = [p.id for p in m.pontos]
    nos, inverso = mm._juntar(np.concatenate([np.array([p.xyz for p in m.pontos], float), local @ r]))
    g = mm.MalhaGerada(nos, np.zeros((0, 4), int), np.zeros(0, int), [], {k: int(inverso[i]) for i, k in enumerate(ids)}, {},
                       [], inverso[inv.reshape(hexas.shape) + len(ids)], dono)
    mm._dividir_barras(m, {p.id: np.array(p.xyz, float) for p in m.pontos}, g)
    return mm._sem_nos_soltos(m, g)


def _grande(n: float) -> ModeloInvalido:
    return ModeloInvalido(f"malha com cerca de {n:.0f} elementos sólidos, acima de {MAXIMO_SOLIDOS}; aumente o tamanho do elemento")


def quads_da_face(m: Modelo, g: mm.MalhaGerada, solido: int, face: int) -> np.ndarray:
    """(n, 4) as faces de elemento à vista na face do sólido, com a normal para fora."""
    s = m.solido(solido)
    base, furos, d = m.prisma(s)
    q = g.pele_quads[g.pele_dono == solido]
    x = g.nos[q]                                                     # (n, 4, 3)
    n = d / np.linalg.norm(d)
    if face in (BASE, TOPO):
        cota = (x - base[0]) @ n - (abs(s.altura) if face == TOPO else 0.0)
        return q[(np.abs(cota) <= 2 * mm.TOL).all(axis=1)]
    lados = [(a, b) for c in (base, *furos) for a, b in zip(c, np.roll(c, -1, axis=0))]
    if not LADO <= face < LADO + len(lados):
        raise ModeloInvalido(f"o sólido {solido} não tem a face {face - LADO + 1}")
    a, b = lados[face - LADO]
    e = (b - a) / np.linalg.norm(b - a)
    r = x - a
    t = r @ e
    fora = np.abs(r @ np.cross(n, e))
    return q[((fora <= 2 * mm.TOL) & (t >= -2 * mm.TOL) & (t <= np.linalg.norm(b - a) + 2 * mm.TOL)).all(axis=1)]


def nome_da_face(m: Modelo, solido: int, face: int) -> str:
    if face in (BASE, TOPO):
        return "Base" if face == BASE else "Topo"
    n = len(m.solido(solido).pontos)
    k = face - LADO + 1
    return f"Lado {k}" if k <= n else f"Vazio, lado {k - n}"


def faces(m: Modelo, solido: int) -> list[int]:
    s = m.solido(solido)
    return list(range(LADO + sum(len(c) for c in (s.pontos, *s.furos))))


