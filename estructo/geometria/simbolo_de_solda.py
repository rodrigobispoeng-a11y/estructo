"""O símbolo de solda (o +) de cada conjunto soldado: onde fica no espaço (MET.25r, pedido do Eng. Rodrigo de 27/12/2026). Sem Qt.

O lugar clicado fica guardado na solda, nos eixos de uma das peças dela: quando a peça anda, gira ou é copiada, o símbolo vai junto. O conjunto
tem um símbolo só, por mais soldas que tenha; a solda de obra entre dois conjuntos tem o dela. Sem lugar guardado (solda de macro, chapa que
nasce soldada, arquivo antigo), o símbolo fica no meio da borda da chapa que está junto da outra peça.
"""
from __future__ import annotations

import math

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


def do_grupo(soldas, solda) -> list[ps.SoldaMetalica]:
    return next((g for g in grupos(soldas) if any(s is solda for s in g)), [])


def soldas_do_simbolo(edificio, ids) -> list[str]:
    """Todas as soldas dos símbolos escolhidos (`ids` pode trazer outras coisas): apagar o símbolo desfaz todas elas."""
    ids = set(ids)
    return [s.id for g in grupos(edificio.soldas_metalicas) if any(s.id in ids for s in g) for s in g] if ids else []


# --- o lugar na peça ----------------------------------------------------------------------------------------------------
def guardar(edificio, solda, ponto) -> tuple[str, tuple, bool]:
    """(peça, lugar nos eixos dela, medido da ponta final) para o ponto do espaço. De preferência numa chapa, que anda com o que se solda."""
    chapas = [c for c in edificio.chapas_metalicas if c.id in solda.ids]
    if chapas:
        c = min(chapas, key=lambda c: min(pa.ate_o_ponto(q, ponto) for q in pa.trechos_da_chapa(c)))
        return c.id, tuple(map(float, c.no_plano(ponto))), False
    por = _por_peca(edificio, solda.ids)
    ident = min((i for i in solda.ids if por.get(i)), key=lambda i: min(pa.ate_o_ponto(q, ponto) for q in por[i]), default="")
    if not ident:
        return "", tuple(map(float, ponto)), False
    comeco, fim = por[ident][0], por[ident][-1]
    a, b = comeco.local(ponto) - (comeco.s0, 0, 0), fim.local(ponto) - (fim.s1, 0, 0)
    do_fim = bool(abs(b[0]) < abs(a[0]))
    return ident, tuple(map(float, b if do_fim else a)), do_fim


def _por_peca(edificio, ids) -> dict[str, list]:
    por: dict[str, list] = {}
    for q in pa.prismas(edificio, set(ids), inteiras=True, quebradas=True):
        por.setdefault(q.id, []).append(q)
    return por


def _guardado(s, chapas: dict, por: dict) -> tuple | None:
    if s.simbolo is None or s.simbolo_em not in s.ids:                # a peça que o levava saiu da solda
        return None
    if (c := chapas.get(s.simbolo_em)) is not None:
        x, y, z = s.simbolo
        return tuple(o + x * a + y * b + z * n for o, a, b, n in zip(c.origem, c.u, c.v, c.normal))
    if not (qs := por.get(s.simbolo_em)):
        return None
    q = qs[-1] if s.simbolo_do_fim else qs[0]
    return _t(q.origem + q.R @ (np.array(s.simbolo) + (q.s1 if s.simbolo_do_fim else q.s0, 0.0, 0.0)))


def lugares(edificio, dos_grupos) -> list[tuple | None]:
    """O ponto do símbolo de cada grupo de soldas, em m."""
    chapas = {c.id: c for c in edificio.chapas_metalicas}
    donas = [dona(g) for g in dos_grupos]
    por = _por_peca(edificio, {i for s in donas for i in s.ids if i not in chapas})
    return [_guardado(s, chapas, por) or _automatico(s, chapas, por) for s in donas]


def dona(grupo) -> ps.SoldaMetalica:
    """A solda que dá o lugar: a que tem o ponto clicado ou, sem nenhuma, a primeira."""
    return next((s for s in reversed(grupo) if s.simbolo is not None and s.simbolo_em in s.ids), grupo[0])


def _automatico(s, chapas: dict, por: dict) -> tuple | None:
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
