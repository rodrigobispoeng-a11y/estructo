"""Propriedades da seção aberta de parede fina pela linha média: área, inércias, torção de Saint-Venant, área setorial,
empenamento e centro de cisalhamento (teoria de Vlasov).

Não converte unidade: entrou em mm, sai em mm. A linha média é uma árvore de paredes retas (aceita ramificação, não
aceita célula fechada); a inércia própria da espessura (b·t³/12) entra nas inércias.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class PropriedadesParedeFina:
    area: float
    xg: float
    yg: float
    ix: float                   # ∫ y² dA, centroidal
    iy: float
    ixy: float
    i1: float                   # maior inércia principal
    i2: float
    angulo: float               # rad, do eixo x ao eixo da maior inércia, anti-horário
    j: float
    cw: float
    xc: float                   # centro de cisalhamento, nas coordenadas da entrada
    yc: float
    x0: float                   # centro de cisalhamento menos centroide
    y0: float
    r0: float                   # raio de giração polar em relação ao centro de cisalhamento
    omega: tuple[float, ...]    # área setorial normalizada em cada nó


def principais(ix: float, iy: float, ixy: float) -> tuple[float, float, float]:
    """Maior e menor inércia e o ângulo do eixo da maior, a partir de x."""
    raio = math.hypot((ix - iy) / 2, ixy)
    angulo = 0.0 if raio <= 1e-12 * (ix + iy) else math.atan2(-ixy, (ix - iy) / 2) / 2
    return (ix + iy) / 2 + raio, (ix + iy) / 2 - raio, angulo


def propriedades_linha_media(nos: Sequence[tuple[float, float]],
                             paredes: Sequence[tuple[int, int, float]]) -> PropriedadesParedeFina:
    if len(paredes) != len(nos) - 1:
        raise ValueError("a linha média tem de ser aberta e ligada: uma parede a menos que os nós")
    x, y = [p[0] for p in nos], [p[1] for p in nos]
    trechos = []
    for i, j, t in paredes:
        b = math.hypot(x[j] - x[i], y[j] - y[i])
        if b <= 0 or t <= 0:
            raise ValueError(f"parede {i}-{j} sem comprimento ou sem espessura")
        trechos.append((i, j, t, b))
    area = sum(b * t for _, _, t, b in trechos)
    xg = sum(b * t * (x[i] + x[j]) / 2 for i, j, t, b in trechos) / area
    yg = sum(b * t * (y[i] + y[j]) / 2 for i, j, t, b in trechos) / area
    x, y = [v - xg for v in x], [v - yg for v in y]

    def integral(f, g) -> float:
        """∫ f·g dA, com f e g lineares em cada parede e dadas nos nós."""
        return sum(b * t / 6 * (2 * f[i] * g[i] + 2 * f[j] * g[j] + f[i] * g[j] + f[j] * g[i]) for i, j, t, b in trechos)

    # inércia própria da espessura: b·t³/12 na direção normal à parede
    ix = integral(y, y) + sum(t ** 3 / 12 * (x[j] - x[i]) ** 2 / b for i, j, t, b in trechos)
    iy = integral(x, x) + sum(t ** 3 / 12 * (y[j] - y[i]) ** 2 / b for i, j, t, b in trechos)
    ixy = integral(x, y) - sum(t ** 3 / 12 * (x[j] - x[i]) * (y[j] - y[i]) / b for i, j, t, b in trechos)

    vizinhos: list[list[int]] = [[] for _ in nos]
    for i, j, _, _ in trechos:
        vizinhos[i].append(j)
        vizinhos[j].append(i)
    omega: list[float | None] = [None] * len(nos)       # polo no centroide, zero no primeiro nó
    omega[0], fila = 0.0, [0]
    while fila:
        i = fila.pop()
        for j in vizinhos[i]:
            if omega[j] is None:
                omega[j] = omega[i] + x[i] * y[j] - x[j] * y[i]
                fila.append(j)
    if any(w is None for w in omega):
        raise ValueError("a linha média tem célula fechada ou trecho solto")

    # o empenamento só enxerga a linha média: as inércias daqui não levam a espessura
    mx, my, mxy = integral(y, y), integral(x, x), integral(x, y)
    wx, wy = integral(omega, x), integral(omega, y)
    det = mx * my - mxy ** 2
    if det <= 1e-12 * max(mx, my) ** 2:                 # uma chapa só: o centro de cisalhamento é o centroide
        x0 = y0 = 0.0
    else:
        x0, y0 = (wy * my - wx * mxy) / det, -(wx * mx - wy * mxy) / det
    omega = [w - x0 * yi + y0 * xi for w, xi, yi in zip(omega, x, y)]
    media = sum(b * t * (omega[i] + omega[j]) / 2 for i, j, t, b in trechos) / area
    omega = [w - media for w in omega]
    i1, i2, angulo = principais(ix, iy, ixy)
    return PropriedadesParedeFina(
        area, xg, yg, ix, iy, ixy, i1, i2, angulo, sum(b * t ** 3 for _, _, t, b in trechos) / 3, integral(omega, omega),
        xg + x0, yg + y0, x0, y0, math.sqrt((ix + iy) / area + x0 ** 2 + y0 ** 2), tuple(omega))
