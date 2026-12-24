"""MF.5: armaduras distribuídas do modelo 2D, para quem não quer desenhar barra por barra (geometria; sem cálculo)."""
from __future__ import annotations

import numpy as np

from estructo.mef.modelo import Armadura, Modelo, ModeloInvalido

MENOR = 0.10                                          # m: pedaço de barra mais curto que isso não entra


def malha_nas_areas(m: Modelo, areas, phi: float, passo: float, cobrimento: float, n: int = 2) -> list[Armadura]:
    """Põe nas áreas (ids) barras horizontais e verticais Ø `phi` (mm) a cada `passo` (m), `n` na espessura, até `cobrimento` (m,
    ao eixo) das bordas e das aberturas. Na divisa com outra área as barras seguem: a borda é a do conjunto. Linhas iguais e seguidas ficam numa armadura só, com repetições."""
    from shapely import LineString, Polygon, union_all
    escolhidas = [m.area(k) for k in areas]
    if not escolhidas or any(a.abertura for a in escolhidas):
        raise ModeloInvalido("escolha uma área de concreto, não uma abertura")
    if passo < 0.02 or phi <= 0 or cobrimento < 0:
        raise ModeloInvalido("a malha pede bitola positiva, espaçamento de 2 cm ou mais e cobrimento não negativo")

    def pol(x):
        return Polygon([(m.ponto(k).x, m.ponto(k).z) for k in x.pontos])

    # as chapas de aço não contam: a barra para no cobrimento do concreto
    concreto = [x for x in m.areas if not x.abertura and m.material(m.espessura(x.espessura).material).fck]
    todas = union_all([pol(x) for x in concreto]).buffer(1e-6, join_style="mitre")          # fecha a divisa
    dentro = todas.buffer(-cobrimento - 1e-6, join_style="mitre").intersection(union_all([pol(x) for x in escolhidas]))
    furos = [pol(x) for x in m.areas if x.abertura]
    if furos:
        dentro = dentro - union_all([f.buffer(cobrimento, join_style="mitre") for f in furos])
    if dentro.is_empty:
        raise ModeloInvalido("não sobra concreto dentro do cobrimento")
    x0, z0, x1, z1 = dentro.bounds
    novas = []
    for vertical in (False, True):
        lo, hi, a0, a1 = (x0, x1, z0, z1) if vertical else (z0, z1, x0, x1)
        k = max(1, int(np.ceil((hi - lo) / passo - 1e-9)))
        pos = np.linspace(lo, hi, k + 1)
        eps = 1e-6 * max(hi - lo, 1.0)                # a primeira e a última correm sobre a borda do recorte
        abertas: dict[tuple, Armadura] = {}
        for i, c in enumerate(pos):
            cc = min(max(c, lo + eps), hi - eps)
            reta = LineString([(cc, a0), (cc, a1)] if vertical else [(a0, cc), (a1, cc)]).intersection(dentro)
            seguem = {}
            for g in getattr(reta, "geoms", [reta]):
                if g.is_empty or g.length < MENOR:
                    continue
                s = sorted(p[1 if vertical else 0] for p in g.coords)
                chave = (round(s[0], 5), round(s[-1], 5))
                x = abertas.get(chave)
                if x is not None:
                    x.vezes += 1
                else:
                    p, q = ((c, 0.0, s[0]), (c, 0.0, s[-1])) if vertical else ((s[0], 0.0, c), (s[-1], 0.0, c))
                    d = float(pos[1] - pos[0])
                    x = m.nova_armadura(p, q, phi, n, 0, (d, 0.0, 0.0) if vertical else (0.0, 0.0, d))
                    novas.append(x)
                seguem[chave] = x
            abertas = seguem
    return novas
