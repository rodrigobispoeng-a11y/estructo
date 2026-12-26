"""AS.2k (D-4165): o pilar de aço que nasce preso no lado de uma viga de aço, por cantoneiras ou chapa, com o centro fora da largura dela. Sem Qt.

O pilar que nasce em viga tem o centro a até meia largura do eixo dela (D-20). No aço o perfil também para ao lado da viga, com a mesa encostada na
dela: a viga o recebe do mesmo jeito, com a distância entre os dois eixos como excentricidade."""
from __future__ import annotations

import math

from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import eixo_no_centroide

FOLGA = 1e-3               # m: a de quem encosta na face, igual à do pórtico (D-1845), e a do centro além da ponta da viga


def preso_no_lado(secao, viga, perfil: str) -> bool:
    """A `secao` do pé do pilar, em perfil, encosta no lado da viga de aço, com o centro entre as pontas dela? Mede do eixo da seção da viga, com o
    alinhamento e a excentricidade."""
    if not perfil or not viga.perfil:
        return False
    eixo = _limpo(eixo_no_centroide(viga.pontos, viga.b, viga.alinhamento, viga.excentricidade))
    if len(eixo) < 2 or not 0.0 <= _abscissa(eixo, pg.centroide(list(secao)), FOLGA) <= pg.comprimento(eixo):
        return False
    lados = list(zip(secao, (*secao[1:], secao[0])))                      # também o vértice da viga poligonal contra a face do pilar
    return min(pg.distancia_ponto_segmento(q, a, b) for pontas, trechos in ((secao, zip(eixo, eixo[1:])), (eixo, lados)) for a, b in trechos
               for q in pontas) <= float(viga.b) / 2 + FOLGA


def topo_da_viga(viga, cota: float, ponto) -> float:
    """m: a altura do topo da viga da planta de `cota` ao lado do `ponto`; na inclinada, entre as das duas pontas."""
    if viga.dfs_fim is None:
        return cota - viga.dfs
    pontos = _limpo(viga.pontos)
    L = pg.comprimento(pontos)
    return cota - viga.dfs - (viga.dfs_fim - viga.dfs) * min(max(_abscissa(pontos, ponto), 0.0), L) / L


def _limpo(pontos) -> list:
    return [p for k, p in enumerate(tuple(map(float, q[:2])) for q in pontos) if k == 0 or math.dist(p, pontos[k - 1][:2]) > pg.TOL]


def _abscissa(eixo, c, folga: float = 0.0) -> float:
    """m: a do ponto do eixo mais perto de `c`; negativa ou além do comprimento se `c` passa mais que `folga` da ponta."""
    melhor, antes = (math.inf, 0.0), 0.0
    for k, (a, b) in enumerate(zip(eixo, eixo[1:])):
        L = math.dist(a, b)
        s = ((c[0] - a[0]) * (b[0] - a[0]) + (c[1] - a[1]) * (b[1] - a[1])) / L
        t = min(max(s, 0.0), L)
        fica = s if k == 0 and s < -folga or k == len(eixo) - 2 and s > L + folga else t
        d = math.dist(c, (a[0] + t * (b[0] - a[0]) / L, a[1] + t * (b[1] - a[1]) / L))
        melhor, antes = min(melhor, (d, antes + fica)), antes + L
    return melhor[1]
