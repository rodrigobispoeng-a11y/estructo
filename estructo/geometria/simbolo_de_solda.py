"""O símbolo de solda (o +) de cada conjunto soldado: onde fica no espaço (MET.41, pedido do Eng. Rodrigo de 27/12/2026). Sem Qt.

O conjunto tem um símbolo só, por mais soldas que tenha, no centro de gravidade das peças dele. A solda de obra une dois conjuntos sem fazer
deles uma peça: o símbolo dela fica na emenda, no meio da borda da chapa que está junto da outra peça.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import pecas_soldadas as ps


# --- os grupos ----------------------------------------------------------------------------------------------------------
def grupos(soldas) -> list[list[ps.SoldaMetalica]]:
    """As soldas que dividem um símbolo: as de cada conjunto de fábrica e as de obra entre os mesmos dois conjuntos."""
    raiz: dict[str, str] = {}

    def achar(i: str) -> str:
        while raiz.setdefault(i, i) != i:
            raiz[i] = raiz[raiz[i]]
            i = raiz[i]
        return i
    for s in soldas:
        if s.uniao != ps.OBRA:
            for i in s.secundarias:
                raiz[achar(i)] = achar(s.principal)
    saida: dict[frozenset, list] = {}
    for s in soldas:
        saida.setdefault(frozenset(map(achar, s.ids)), []).append(s)
    return list(saida.values())


def soldas_do_simbolo(edificio, ids) -> list[str]:
    """Todas as soldas dos símbolos escolhidos (`ids` pode trazer outras coisas): apagar o símbolo desfaz todas elas."""
    ids = set(ids)
    return [s.id for g in grupos(edificio.soldas_metalicas) if any(s.id in ids for s in g) for s in g] if ids else []


# --- o lugar ------------------------------------------------------------------------------------------------------------
def lugares(edificio, dos_grupos) -> list[tuple | None]:
    """O ponto do símbolo de cada grupo de soldas, em m."""
    chapas = {c.id: c for c in edificio.chapas_metalicas}
    por: dict[str, list] = {}
    perfis = {i for g in dos_grupos for s in g for i in s.ids if i not in chapas}
    for q in pa.prismas(edificio, perfis, quebradas=True) if perfis else ():
        por.setdefault(q.id, []).append(q)
    return [_na_emenda(g[0], chapas, por) if g[0].uniao == ps.OBRA else centro_de_gravidade({i for s in g for i in s.ids}, chapas, por)
            for g in dos_grupos]


def centro_de_gravidade(ids, chapas: dict, por: dict) -> tuple | None:
    """m, das peças juntas, todas de aço. O furo e o esquadro da ponta não contam: mudam o centro em milímetros."""
    massa, momento = 0.0, np.zeros(3)
    for i in sorted(ids):
        cheio = chapas[i].cheio if i in chapas else 1.0
        for q in pa.trechos_da_chapa(chapas[i]) if i in chapas else por.get(i, ()):
            v, m = _momentos(q.secao, q.secao1, q.vazio, q.s0, q.s1)
            for a in q.aberturas:
                menos, seu = _momentos(a, (), (), q.s0, q.s1)
                v, m = v - menos, m - seu
            massa += v * cheio
            momento += (v * q.origem + q.R @ m) * cheio
    return _t(momento / massa) if massa > 0 else None


@lru_cache(maxsize=4096)
def _momentos(secao, secao1, vazio, s0: float, s1: float) -> tuple[float, np.ndarray]:
    """(volume, volume × centro), nos eixos do prisma. Regra de Simpson, exata até o 3º grau: vale para a seção que varia por igual."""
    a, b = np.array(secao, float), np.array(secao1 or secao, float)
    volume, momento = 0.0, np.zeros(3)
    for peso, t in ((1, 0.0), (4, 0.5), (1, 1.0)):
        area, estatico = _area((1 - t) * a + t * b)
        if len(vazio) > 2:
            menos, seu = _area(np.array(vazio, float))
            area, estatico = area - menos, estatico - seu
        p = peso * (s1 - s0) / 6
        volume += p * area
        momento += p * np.array([area * (s0 + t * (s1 - s0)), *estatico])
    return volume, momento


def _area(p: np.ndarray) -> tuple[float, np.ndarray]:
    """(área, área × centro) do polígono, pelo teorema de Green, em qualquer sentido."""
    q = np.roll(p, -1, 0)
    c = p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]
    sinal = math.copysign(1.0, c.sum())
    return sinal * c.sum() / 2, sinal * ((p + q) * c[:, None]).sum(0) / 6


def _na_emenda(s, chapas: dict, por: dict) -> tuple | None:
    ids = [i for i in s.ids if i in chapas or por.get(i)]
    if len(ids) < 2:
        return None
    a = ids[0]
    b = next((i for i in ids[1:] if i in chapas), ids[1])
    if b not in chapas and a in chapas:
        a, b = b, a
    outra = por.get(a) or pa.trechos_da_chapa(chapas[a])
    if b in chapas:
        c = chapas[b]
        pontos = [np.array(c.ponto(*q)) for q in c.contorno]
        meios = [(p + q) / 2 for p, q in zip(pontos, [*pontos[1:], pontos[0]])]
        meios.append(sum(pontos) / len(pontos))                       # a chapa encostada de face
        return _t(min(meios, key=lambda m: round(min(_ate_o_aco(q, m) for q in outra), 4)))
    return _t(min((_entre_eixos(p, q) for p in outra for q in por[b]), key=lambda x: x[0])[1])


def _ate_o_aco(q, ponto) -> float:
    """m, do ponto à seção de verdade: na alma do perfil I, a borda solta do enrijecedor não conta como junto dela."""
    from shapely.geometry import Point
    s, u, v = q.local(ponto)
    return math.hypot(max(q.s0 - s, s - q.s1, 0.0), q.poligono.distance(Point(u, v)))


def _entre_eixos(p, q) -> tuple[float, np.ndarray]:
    """(distância, meio) do trecho mais curto entre os eixos de dois perfis."""
    a0, a1, b0, b1 = (x.origem + x.R[:, 0] * s for x in (p, q) for s in (x.s0, x.s1))
    pares = []
    u, v, w = a1 - a0, b1 - b0, a0 - b0
    uu, uv, vv, uw, vw = u @ u, u @ v, v @ v, u @ w, v @ w
    if (det := uu * vv - uv * uv) > 1e-9 * uu * vv:
        s, t = (uv * vw - vv * uw) / det, (uu * vw - uv * uw) / det
        if 0 <= s <= 1 and 0 <= t <= 1:
            pares.append((a0 + s * u, b0 + t * v))
    for x, c0, d in ((a0, b0, v), (a1, b0, v), (b0, a0, u), (b1, a0, u)):
        pares.append((x, c0 + min(1.0, max(0.0, (x - c0) @ d / (d @ d))) * d))
    x, y = min(pares, key=lambda k: math.dist(*k))
    return math.dist(x, y), (x + y) / 2


def _t(p) -> tuple:
    return tuple(float(c) for c in p)
