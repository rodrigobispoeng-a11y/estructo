"""As telhas e os painéis de fechamento na vista 3D e no IFC (AS.9a): uma malha fechada por chapa, com a onda do produto. Sem Qt.

Só a vista usa estes sólidos (3D, perspectivas, IFC e viewer), como as peças pré-moldadas: não entram nos cortes nem nos quantitativos de concreto e fôrma.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from estructo.geometria.solidos import SolidoMalha
from estructo.modelo import produtos_fechamento as pr

TIPO = "Fechamento"
SOBRE = 0.003                # m: a chapa de cima, na emenda, fica sobre a de baixo


@dataclass(frozen=True)
class ChapaNaVista(SolidoMalha):
    produto: str = field(default="", kw_only=True)
    area: float = field(default=0.0, kw_only=True)            # m²
    massa: float = field(default=0.0, kw_only=True)           # kg
    arremate: str = field(default="", kw_only=True)           # AS.9c: «Cumeeira», «Cantos»…; vazio na chapa
    pinos: int = field(default=0, kw_only=True)               # AS.9g: conectores da viga mista nesta malha


def de_fechamentos(edificio, somente=None) -> dict[str, list[SolidoMalha]]:
    """Macro → as chapas dela. A que não se monta (a terça saiu do lugar) fica sem sólido; a lista de chapas diz por quê."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import fechamentos as fc
    from estructo.modelo import vigas_mistas as mistas
    saida = {}
    dos_pinos = [t for t in mistas.trechos(edificio)[0] if t.linhas and (somente is None or t.macro_id in somente)]        # AS.9g
    for c in edificio.conjuntos_metalicos:
        if c.tipo in cj.SEM_BARRAS and (somente is None or c.id in somente):
            try:
                p = fc.paginar(edificio, c)
            except cj.ConjuntoInvalido:
                saida[c.id] = []
                continue
            saida[c.id] = [_chapa(c, p, x, k) for k, x in enumerate(p.chapas, 1)] + [_arremate(c, x, k) for k, x in enumerate(p.pecas, 1)]
            saida[c.id] += [_pinos(c, p.faces[t.face], t, k) for k, t in enumerate((t for t in dos_pinos if t.macro_id == c.id), 1)]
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
    saida = {c.id for c in macros if ids.intersection((*c.base, *(i for m in fc.macros_de_apoio(edificio, c) for i in m.barras.values())))} if ids else set()
    if any(e.tipo in ("Viga", "BarraMetalica") for e in entradas):                      # AS.9g: os pinos seguem a viga
        saida |= {c.id for c in macros if c.parametros.get("viga_mista")}
    return saida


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
                        vertices=vs, triangulos=tuple(map(tuple, faces.tolist())), arestas=tuple(map(tuple, borda.tolist())), cor=pr.LEITOSA if chapa.translucida else p.produto.cor,
                        volume_exato=chapa.area * (p.da_chapa(chapa).nucleo or p.da_chapa(chapa).e), nome=c.nome,
                        produto=p.nome_da(chapa), area=chapa.area, massa=chapa.area * p.da_chapa(chapa).peso)


def _barra_dobrada(peca) -> tuple[list, list, list]:
    """AS.9m: a barra chata do suporte, com as quinas em meia-esquadria. O caminho das abas é a meia espessura."""
    eixo = np.array([aba[0] for aba in peca.abas] + [peca.abas[-1][3]])
    ao_lado = np.subtract(peca.abas[0][1], peca.abas[0][0])
    lados = np.cross(np.diff(eixo, axis=0), ao_lado)
    lados /= np.linalg.norm(lados, axis=1)[:, None]
    antes, depois = np.vstack([lados[:1], lados]), np.vstack([lados, lados[-1:]])
    fora = (antes + depois) / (1 + np.sum(antes * depois, axis=1))[:, None] * peca.espessura / 2
    vs = [tuple(p.tolist()) for e, f in zip(eixo, fora) for p in (e + f, e + ao_lado + f, e + ao_lado - f, e - f)]
    fim = 4 * (len(eixo) - 1)
    tris, arestas = [(0, 1, 2), (0, 2, 3), (fim + 2, fim + 1, fim), (fim + 3, fim + 2, fim)], []
    for o in range(0, fim, 4):
        for i in range(4):
            j = (i + 1) % 4
            tris += [(o + j, o + i, o + i + 4), (o + j, o + i + 4, o + j + 4)]
            arestas.append((o + i, o + i + 4))
    return vs, tris, arestas + [(o + i, o + (i + 1) % 4) for o in range(0, fim + 4, 4) for i in (range(4) if o in (0, fim) else (0, 2))]         # sem o risco da meia-esquadria


def _arremate(c, peca, numero: int) -> ChapaNaVista:
    """Uma caixa fina por aba, em volta do retângulo dela."""
    from estructo.geometria.solidos_metalicos import _silhueta
    from estructo.modelo import arremates_fechamento as ar
    vs, tris, arestas = [], [], []
    if peca.tipo in ar.DE_BARRA:
        vs, tris, arestas = _barra_dobrada(peca)
    for aba in peca.abas if peca.tipo not in ar.DE_BARRA else ():
        q = np.array(aba)
        n = np.cross(q[1] - q[0], q[2] - q[1])
        n *= peca.espessura / 2 / np.linalg.norm(n)
        o = len(vs)
        vs += [*map(tuple, (q + n).tolist()), *map(tuple, (q - n).tolist())]
        tris += [(o, o + 1, o + 2), (o, o + 2, o + 3), (o + 6, o + 5, o + 4), (o + 7, o + 6, o + 4)]
        for i in range(4):
            j = (i + 1) % 4
            tris += [(o + j, o + i, o + i + 4), (o + j, o + i + 4, o + j + 4)]
            if peca.tipo != ar.CONDUTOR or i % 2 == 0:       # no tubo, as emendas dos lados não são quinas
                arestas.append((o + i, o + j))
    zs = [p[2] for p in vs]
    return ChapaNaVista(f"{c.id}:{peca.pavimento_id}:A{numero}", c.id, TIPO, peca.pavimento_id, 1, _silhueta(tuple(vs)), (), min(zs), max(zs),
                        vertices=tuple(vs), triangulos=tuple(tris), arestas=tuple(arestas), volume_exato=peca.massa / 7850, nome=c.nome,
                        produto=peca.nome, area=peca.area, massa=peca.massa, arremate=peca.tipo)


LADOS = 16


def _pinos(c, face, trecho, numero: int) -> ChapaNaVista:
    """Os pinos de uma viga numa malha só: o fuste, da mesa à cabeça, e a cabeça."""
    from estructo.geometria.solidos_metalicos import _silhueta
    from estructo.modelo import vigas_mistas as mistas
    cabeca, alta = mistas.CABECAS[trecho.d]
    giro = np.arange(LADOS) * 2 * np.pi / LADOS
    niveis = ((trecho.d / 2, 0.0), (trecho.d / 2, trecho.hcs - alta), (cabeca / 2, trecho.hcs - alta), (cabeca / 2, trecho.hcs))
    um = np.array([(r * np.cos(g), r * np.sin(g), y) for r, y in niveis for g in giro])
    k = np.arange(LADOS)
    j = (k + 1) % LADOS
    faces = [np.column_stack([a, b, d]) for n in range(3) for a, b, d in ((n * LADOS + k, n * LADOS + j, (n + 1) * LADOS + j),
                                                                       (n * LADOS + k, (n + 1) * LADOS + j, (n + 1) * LADOS + k))]
    meio = k[1:-1]
    faces += [np.column_stack([0 * meio, meio + 1, meio]), 3 * LADOS + np.column_stack([0 * meio, meio, meio + 1])]
    faces = np.vstack(faces)
    arestas = np.vstack([np.column_stack([n * LADOS + k, n * LADOS + j]) for n in (2, 3)])
    pontos = np.array(trecho.pontos(face))
    todos = (pontos[:, None, :] + um[None, :, :2]).reshape(-1, 2)
    vertices = np.array(face.no_espaco(todos[:, 0], todos[:, 1], np.tile(um[:, 2], len(pontos))))
    s = np.subtract(face.pontos[1], face.pontos[0])
    if np.dot(np.cross(face.t, s), face.normais[0]) < 0:
        faces = faces[:, ::-1]
    salto = np.arange(len(pontos))[:, None, None] * len(um)
    vs, zs = tuple(map(tuple, vertices.tolist())), vertices[:, 2]
    massa = len(pontos) * mistas.massa_do_pino(trecho.d, trecho.hcs)
    return ChapaNaVista(f"{c.id}:{face.pavimento_id}:P{numero}", c.id, TIPO, face.pavimento_id, 1, _silhueta(vs), (), float(zs.min()), float(zs.max()),
                        vertices=vs, triangulos=tuple(map(tuple, (faces + salto).reshape(-1, 3).tolist())),
                        arestas=tuple(map(tuple, (arestas + salto).reshape(-1, 2).tolist())), volume_exato=massa / mistas.ACO, nome=c.nome,
                        produto=trecho.pino, massa=massa, pinos=len(pontos))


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
