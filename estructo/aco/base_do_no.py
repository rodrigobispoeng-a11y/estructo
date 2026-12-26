"""MET.22b5: a chapa de base do pilar para a chapa de nó do contraventamento que chega nela, e se as duas batem nos chumbadores (D-3405). Sem Qt."""
from __future__ import annotations

import math

import numpy as np

from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import perfis_metalicos as pf

ARRUELA = 9.5                    # mm, a da macro e a dos critérios
LIVRE = 5.0                      # mm, entre a chapa ou a barra e a porca ou a arruela
PONTOS = 25                      # do chumbador, em que se mede a distância à barra
FOLGAS = range(15, 215, 10)      # mm, da barra ao topo da chapa de base


def do_pilar(edificio, r, prismas) -> gl.Base:
    """A placa de base lançada no pilar ou, sem ela, a dos critérios (`fabricacao`). `prismas`: os do pilar."""
    from estructo.aco import fabricacao as fb
    q = min(prismas, key=lambda q: float(q.origem[2]) + q.s0)
    for x in edificio.ligacoes_metalicas:
        if x.tipo != lm.BASE or not x.pecas or x.pecas[0] != q.id:
            continue
        c = next((c for c in edificio.chapas_metalicas if c.id == x.criadas.get("CH")), None)
        g = next((g for g in edificio.parafusos_metalicos if g.id == x.criadas.get("CB")), None)
        if c is None or g is None:
            continue
        d = fb.PARAFUSOS[g.diametro][0]
        topo = max(c.ponto(*p, z)[2] for z in c.faixa for p in c.contorno)
        return gl.Base(topo, tuple(tuple(c.ponto(*p)[:2]) for p in c.contorno), tuple(tuple(p[:2]) for p in g.lugares), d, _acima_da_chapa(d), c.id)
    parte = fb.base_tipica(r, q.nome)
    d = fb.PARAFUSOS[r.chumbador][0]
    us, vs = [p[0] for p in q.secao], [p[1] for p in q.secao]
    o = np.array(q.origem, float) + (min(us) + max(us)) / 2 * q.R[:, 1] + (min(vs) + max(vs)) / 2 * q.R[:, 2]

    def no_plano(u, v) -> tuple:
        return tuple((o + u / 1000 * q.R[:, 1] + v / 1000 * q.R[:, 2])[:2])
    _s0, t, u0, u1, v0, v1 = parte.caixa
    return gl.Base(float(q.origem[2]) + q.s0 + (r.grout + t) / 1000, tuple(no_plano(*p) for p in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))),
                   tuple(no_plano(f.u, f.v) for f in parte.furos), d, _acima_da_chapa(d))


def _acima_da_chapa(d: float) -> float:
    return ARRUELA + 3 * d + 20.0                            # porca, contraporca e folga (`Regras.rosca_do_chumbador`), com o arredondamento


def bate(base: gl.Base, edificio, feito) -> bool:
    """A chapa de nó ou uma das barras cortadas fica a menos de 5 mm de uma arruela ou de uma porca."""
    porca, arruela = 1.625 * base.d / math.sqrt(3), 2.5 * math.ceil(3 * base.d / 5.0) * math.sqrt(2)          # raios: do sextavado e do canto da arruela
    trechos = []
    for x, y in base.chumbadores:
        pe = np.array((x, y, base.topo))
        trechos += [(pe, pe + (0, 0, ARRUELA / 1000), arruela), (pe, pe + (0, 0, base.alto / 1000), porca)]
    barras = {b.id: b for b in edificio.barras_metalicas}
    desvios = {i: np.array(d, float) for i, _k, d in feito.desvios}
    for a, z, raio in trechos:
        if any(_da_chapa(c, a, z) < raio + LIVRE for c in feito.chapas.values()):
            return True
        for i, corte, _b, n in feito.cortes:
            if i in barras and _da_barra(barras[i], np.array(corte, float) + desvios.get(i, 0.0), -np.array(n, float), a, z) < raio + LIVRE:
                return True
    return False


def _da_barra(b, inicio, dentro, a, z) -> float:
    """mm, do trecho vertical do chumbador à barra que começa em `inicio`, no lugar em que ela encosta na chapa."""
    from shapely import distance, points
    from shapely.geometry import Polygon
    _s, u, v = (np.array(q, float) for q in bm.eixos_locais(b.inicio, b.fim, b.angulo))
    p = a + np.linspace(0.0, 1.0, PONTOS)[:, None] * (z - a) - inicio
    fora = distance(Polygon(pf.contorno(pf.perfil(b.perfil))), points(np.column_stack([p @ u, p @ v])))
    return 1000.0 * float(np.hypot(np.maximum(0.0, -(p @ dentro)), fora).min())


def _da_chapa(c, a, z) -> float:
    """mm, do trecho vertical do chumbador à chapa."""
    from shapely.geometry import LineString, Polygon
    o = np.array(c.ponto(0.0, 0.0), float)
    x, y = np.array(c.ponto(1.0, 0.0)) - o, np.array(c.ponto(0.0, 1.0)) - o
    n = np.cross(x, y)
    lado = max(0.0, 1000 * abs(float((a - o) @ n)) - c.espessura / 2)
    no_plano = 1000 * LineString([((q - o) @ x, (q - o) @ y) for q in (a, z)]).distance(Polygon(c.contorno))
    return math.hypot(lado, no_plano)
