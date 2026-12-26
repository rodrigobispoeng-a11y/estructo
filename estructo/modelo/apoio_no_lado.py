"""AS.2k (D-4165): o pilar de aço que nasce preso no lado de uma viga de aço, por cantoneiras ou chapa, com o centro fora da largura dela. Sem Qt.

O pilar que nasce em viga tem o centro a até meia largura do eixo dela (D-20). No aço o perfil também para ao lado da viga, com a mesa encostada na
dela: a viga o recebe do mesmo jeito, com a distância entre os dois eixos como excentricidade."""
from __future__ import annotations

from itertools import pairwise

from estructo.geometria import poligonos as pg

FOLGA = 1e-3               # m: a de quem encosta na face, igual à do pórtico (D-1845)


def preso_no_lado(secao, pontos, viga, perfil: str) -> bool:
    """A `secao` do pé do pilar, em perfil, encosta no lado da viga de aço de eixo `pontos`, com o centro entre as pontas de um trecho dela?"""
    if not perfil or not viga.perfil:
        return False
    c = pg.centroide(list(secao))
    for a, b in pairwise(tuple(map(float, q[:2])) for q in pontos):
        dx, dy = b[0] - a[0], b[1] - a[1]
        if 0.0 <= (c[0] - a[0]) * dx + (c[1] - a[1]) * dy <= dx * dx + dy * dy and dx * dx + dy * dy > pg.TOL ** 2 and \
                min(pg.distancia_ponto_segmento(q, a, b) for q in secao) <= float(viga.b) / 2 + FOLGA:
            return True
    return False
