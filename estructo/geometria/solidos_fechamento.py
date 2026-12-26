"""As telhas e os painéis de fechamento na vista 3D e no IFC (AS.9a): uma malha fechada por chapa, com a onda do produto. Sem Qt.

Só a vista usa estes sólidos (3D, perspectivas, IFC e viewer), como as peças pré-moldadas: não entram nos cortes nem nos quantitativos de concreto e fôrma.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from estructo.geometria.solidos import SolidoMalha

TIPO = "Fechamento"
SOBRE = 0.003                # m: a chapa de cima, na emenda, fica sobre a de baixo


@dataclass(frozen=True)
class ChapaNaVista(SolidoMalha):
    produto: str = field(default="", kw_only=True)
    area: float = field(default=0.0, kw_only=True)            # m²
    massa: float = field(default=0.0, kw_only=True)           # kg


def de_fechamentos(edificio, somente=None) -> dict[str, list[SolidoMalha]]:
    """Macro → as chapas dela. A que não se monta (a terça saiu do lugar) fica sem sólido; a lista de chapas diz por quê."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import fechamentos as fc
    saida = {}
    for c in edificio.conjuntos_metalicos:
        if c.tipo in cj.SEM_BARRAS and (somente is None or c.id in somente):
            try:
                p = fc.paginar(edificio, c)
            except cj.ConjuntoInvalido:
                saida[c.id] = []
                continue
            saida[c.id] = [_chapa(c, p, x, k) for k, x in enumerate(p.chapas, 1)]
    return saida


def afetados(edificio, diferenca) -> set[str]:
    """As macros de chapa que a diferença pode mudar: a da barra em que se apoiam, e todas quando muda uma macro (terças, parede, porta)."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import fechamentos as fc
    macros = [c for c in edificio.conjuntos_metalicos if c.tipo in cj.SEM_BARRAS]
    entradas = (*diferenca.criados, *diferenca.alterados, *diferenca.apagados) if macros else ()
    if any(e.tipo == "ConjuntoMetalico" for e in entradas):
        return {c.id for c in macros}
    ids = {e.id for e in entradas if e.tipo in ("BarraMetalica", "Pilar")}
    return {c.id for c in macros if ids.intersection((*c.base, *(i for m in fc.macros_de_apoio(edificio, c) for i in m.barras.values())))} if ids else set()


def _chapa(c, p, chapa, numero: int) -> ChapaNaVista:
    from estructo.geometria.solidos_metalicos import _silhueta
    face, secao = p.faces[chapa.face], p.produto.secao(p.variante)
    pontos, tris = _malha_plana(chapa, [chapa.t0 + x for x, *_ in secao], face.s[1:-1])
    x = pontos[:, 0] - chapa.t0
    onde = [q[0] for q in secao]
    h = SOBRE * chapa.fiada if not p.produto.em_placas else 0.0
    baixo, cima = (np.interp(x, onde, [q[k] for q in secao]) + h for k in (1, 2))
    vertices = np.vstack([face.no_espaco(pontos[:, 0], pontos[:, 1], y) for y in (cima, baixo)])
    n = len(pontos)
    dirigidas = np.vstack([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    chave = dirigidas.min(axis=1) * n + dirigidas.max(axis=1)
    _v, qual, vezes = np.unique(chave, return_inverse=True, return_counts=True)
    borda = dirigidas[vezes[qual.ravel()] == 1]              # os lados de um triângulo só: o contorno da chapa
    i, j = borda[:, 0], borda[:, 1]
    faces = np.vstack([tris, tris[:, ::-1] + n, np.column_stack([j, i, i + n]), np.column_stack([j, i + n, j + n])])
    s = np.subtract(face.pontos[1], face.pontos[0])
    if np.dot(np.cross(face.t, s), face.normais[0]) < 0:
        faces = faces[:, ::-1]
    vs = tuple(map(tuple, vertices.tolist()))
    zs = vertices[:, 2]
    return ChapaNaVista(f"{c.id}:{face.pavimento_id}:{numero}", c.id, TIPO, face.pavimento_id, 1, _silhueta(vs), (), float(zs.min()), float(zs.max()),
                        vertices=vs, triangulos=tuple(map(tuple, faces.tolist())), arestas=tuple(map(tuple, borda.tolist())), cor=p.produto.cor,
                        volume_exato=chapa.area * (p.variante.nucleo or p.variante.e), nome=c.nome,
                        produto=f"{p.produto.nome}, {p.variante.nome}", area=chapa.area, massa=chapa.area * p.variante.peso)


def _malha_plana(chapa, ts, ss) -> tuple[np.ndarray, np.ndarray]:
    """A chapa em (t, s), triangulada, com os lados nas dobras da onda (`ts`) e do telhado (`ss`)."""
    xs, ys = zip(*chapa.contorno)
    ts = [min(xs), *(x for x in ts if min(xs) + 1e-6 < x < max(xs) - 1e-6), max(xs)]
    ss = [min(ys), *(float(y) for y in ss if min(ys) + 1e-6 < y < max(ys) - 1e-6), max(ys)]
    if not chapa.furos and chapa.area > chapa.largura * chapa.comprimento - 1e-7:
        a, b = np.meshgrid(ts, ss, indexing="ij")
        i, j = (k.ravel() for k in np.meshgrid(np.arange(len(ts) - 1), np.arange(len(ss) - 1), indexing="ij"))
        p = i * len(ss) + j
        q = p + len(ss)
        return np.column_stack([a.ravel(), b.ravel()]), np.vstack([np.column_stack([p, q, q + 1]), np.column_stack([p, q + 1, p + 1])])
    from shapely.geometry import Polygon, box

    from estructo.geometria.triangulacao import triangular_robusto
    inteira, indice, tris = Polygon(chapa.contorno, chapa.furos), {}, []
    for x0, x1 in zip(ts, ts[1:]):
        for y0, y1 in zip(ss, ss[1:]):
            parte = inteira.intersection(box(x0, y0, x1, y1))
            for q in getattr(parte, "geoms", [parte]):
                if q.geom_type != "Polygon" or q.area < 1e-9:
                    continue
                pts, ts_ = triangular_robusto(tuple(q.exterior.coords)[:-1], [tuple(f.coords)[:-1] for f in q.interiors])
                ids = [indice.setdefault((round(x, 6), round(y, 6)), len(indice)) for x, y in pts]
                tris += [t for t in (tuple(ids[k] for k in t) for t in ts_) if len(set(t)) == 3]
    return np.array(list(indice)), np.array(tris)
