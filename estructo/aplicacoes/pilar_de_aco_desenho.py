"""O pilar metálico nos detalhes de sapata e bloco (Eng. Rodrigo, 25/12/2026): a seção real dos perfis na planta e as arestas à vista deles nos
cortes, sem arranques nem «PREVER ARRANQUES». Só para o pilar em perfil de aço; o de concreto segue o desenho de sempre. Sem Qt.
"""
from __future__ import annotations

import math

SUAVE = math.cos(math.radians(20.0))          # vértice de círculo aproximado: não é aresta


def em_vista(contornos, eixo: str) -> tuple[list[tuple[float, float]], list[float]]:
    """([(u0, u1)] da projeção dos perfis, unida; as posições u das arestas verticais à vista). O corte A-A (eixo "x") é visto de baixo e o B-B
    (eixo "y"), da direita, como em `sapata_desenho.vista_alem`. O perfil não é cortado: aparece inteiro, e o da frente esconde o de trás."""
    secoes = [[(x, y) if eixo == "x" else (y, -x) for x, y in c] for c in contornos]        # (u, profundidade): a menor está na frente

    def frente(u: float) -> float:
        return min((wa + (u - ua) / (ub - ua) * (wb - wa) for c in secoes for (ua, wa), (ub, wb) in zip(c, c[1:] + c[:1])
                    if min(ua, ub) < u < max(ua, ub)), default=math.inf)
    us = set()
    for c in secoes:
        for (ua, wa), (u, w), (ub, wb) in zip(c[-1:] + c[:-1], c, c[1:] + c[:1]):
            d1, d2 = (u - ua, w - wa), (ub - u, wb - w)
            n = math.hypot(*d1) * math.hypot(*d2)
            lisa = n > 0 and (d1[0] * d2[0] + d1[1] * d2[1]) / n > SUAVE and d1[0] * d2[0] > 0
            if not lisa and w <= max(frente(u - 1e-6), frente(u + 1e-6)) + 1e-5:
                us.add(round(u, 5))
    faixas: list[list[float]] = []
    for u0, u1 in sorted((min(q[0] for q in c), max(q[0] for q in c)) for c in secoes):
        if faixas and u0 <= faixas[-1][1] + 1e-6:
            faixas[-1][1] = max(faixas[-1][1], u1)
        else:
            faixas.append([u0, u1])
    return [tuple(f) for f in faixas], sorted(us)


def na_planta(f, nivel: int, contornos) -> None:
    """A seção cheia, como a dos pilares, com o contorno do perfil."""
    from estructo.aplicacoes.sapata_desenho import COR_PILAR
    from estructo.desenho import documento as dd
    from estructo.modelo.elementos import DesenhoPlanta
    for c in contornos:
        f.objetos.append(dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=list(c), padrao_hachura="Sólida", cor=COR_PILAR, opacidade=1.0)))
        f.prim(nivel, "Polilinha", list(c), fechada=True)


def no_corte(f, nivel: int, contornos, eixo: str, z: float, topo: float, quebra: float) -> list[tuple[float, float]]:
    """Os perfis em vista do topo da fundação (`z`) à linha de interrupção (`topo`, com o zigue-zague de `quebra`). Devolve as faixas."""
    faixas, us = em_vista(contornos, eixo)
    for u in us:
        f.prim(nivel, "Linha", [(u, z), (u, topo)])
    for a, b in faixas:
        m = b - a
        f.prim(nivel, "Polilinha", [(a - 0.15 * m, topo), (a + 0.4 * m, topo), (a + 0.47 * m, topo + quebra), (a + 0.53 * m, topo - quebra),
                                    (a + 0.6 * m, topo), (b + 0.15 * m, topo)])
    return faixas
