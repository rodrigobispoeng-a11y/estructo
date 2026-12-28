"""PRE.23s (D-3624): para onde o gancho de uma barra longitudinal pode virar no plano da seção, com o cobrimento. O cálculo da viga pré-moldada
só adota barras cujos ganchos cabem; «Ferros em 3D» escolhe entre as mesmas direções a que não encontra outra barra."""
from __future__ import annotations

import math

from estructo.geometria.poligonos import distancia_ponto_segmento

PASSO_GRAUS = 2
_FOLGA = 1e-6                           # m, dos arredondamentos


def direcoes(contorno, u: float, z: float, reto: float, folga: float, para: float, sobe: float) -> list[tuple[float, float]]:
    """As pontas (u, z) do gancho de `reto` m que sai de (u, z) e fica a `folga` m ou mais das faces do `contorno`, na ordem de preferência: em pé,
    deitando de 10 em 10 graus para o lado `para` (+1 ou -1), de 2 em 2, e do outro lado. `sobe`: +1 para cima, -1 para baixo."""
    lados = list(zip(contorno, (*contorno[1:], contorno[0])))
    graus = [*range(90, -1, -10), *(g for g in range(90, -1, -PASSO_GRAUS) if g % 10)]
    saida = []
    for lado in (para, -para):
        for g in graus if lado == para else graus[1:]:
            fim = u + lado * reto * math.cos(math.radians(g)), z + sobe * reto * math.sin(math.radians(g))
            if dentro(contorno, fim) and all(entre_segmentos(*q, (u, z), fim) >= folga - _FOLGA for q in lados):
                saida.append(fim)
    return saida


def dentro(contorno, p) -> bool:
    """O ponto está dentro do contorno?"""
    x, y = p
    cruza = sum((ya > y) != (yb > y) and x < xa + (xb - xa) * (y - ya) / (yb - ya)
                for (xa, ya), (xb, yb) in zip(contorno, (*contorno[1:], contorno[0])))
    return cruza % 2 == 1


def entre_segmentos(a, b, c, d) -> float:
    """Distância entre os segmentos a-b e c-d."""
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if lado(a, b, c) * lado(a, b, d) < 0.0 and lado(c, d, a) * lado(c, d, b) < 0.0:
        return 0.0
    return min(distancia_ponto_segmento(a, c, d), distancia_ponto_segmento(b, c, d), distancia_ponto_segmento(c, a, b),
               distancia_ponto_segmento(d, a, b))


def ordem(barras, fins, junta: float) -> tuple[list[int], bool]:
    """(índices das `barras` [(u, z)] na ordem de montagem, se todos os ganchos cabem). O gancho da barra posta depois não passa pelas que já estão, a
    menos de `junta` m entre os eixos; o da posta antes pode passar, e as seguintes param atrás dele. `fins[k]`: em cada ponta da peça, os fins do
    gancho da barra k que cabem no concreto."""
    resta, do_fim, cabem = list(range(len(barras))), [], True
    while resta:
        def livre(k):
            outras = [barras[o] for o in resta if o != k]               # noqa: B023 - usada só nesta volta
            return all(any(all(distancia_ponto_segmento(o, barras[k], fim) >= junta for o in outras) for fim in lista) for lista in fins[k])
        k = next((k for k in reversed(resta) if livre(k)), None)
        if k is None:
            k, cabem = resta[-1], False
        resta.remove(k)
        do_fim.append(k)
    return do_fim[::-1], cabem
