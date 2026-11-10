"""Conexão automática da ponta da viga (pedido do Eng. Rodrigo, 09/11/2026 22h19). Sem Qt.

Ao lançar uma viga, se o último clique cai perto de outra viga quase perpendicular ao último trecho, a ponta vai para
o eixo dessa viga, mantendo a direção do trecho (interseção das duas retas), e as duas passam a se encontrar.

Hipóteses (D-43, conservadoras e ajustáveis): "perto" = distância do clique ao eixo da outra viga até a meia largura
dela mais FOLGA_M; "não paralela" = ângulo entre os eixos a até ANGULO_GRAUS de 90° (10/11/2026: a viga que chega inclinada também
liga; antes eram 30°); o ponto no eixo tem de cair
dentro do trecho da outra viga (sem ligar no prolongamento; perto da ponta valem os snaps de extremidade).
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

FOLGA_M = 0.20          # m além da meia largura da viga encontrada (D-43)
ANGULO_GRAUS = 75.0     # tolerância em torno de 90°: liga toda viga a 15° ou mais da paralela (D-43, 10/11/2026)

Ponto = tuple[float, float]


def _intersecao(p: Ponto, d: Ponto, a: Ponto, e: Ponto) -> tuple[float, float] | None:
    """Parâmetros (t, s) de p + t·d = a + s·e; None se paralelas (regra de Cramer)."""
    det = d[0] * (-e[1]) - d[1] * (-e[0])
    if abs(det) < 1e-12:
        return None
    rx, ry = a[0] - p[0], a[1] - p[1]
    t = (rx * (-e[1]) - ry * (-e[0])) / det
    s = (d[0] * ry - d[1] * rx) / det
    return t, s


def ligar_ponta(pontos: Sequence[Ponto], vigas: Iterable[tuple[Sequence[Ponto], float]]) -> tuple[list[Ponto], int | None]:
    """Pontos da viga com a última ponta levada ao eixo da viga perpendicular mais próxima, e o índice dessa viga na
    lista (None quando nenhuma serve). `vigas`: (pontos do eixo, largura b em m) das vigas do pavimento."""
    pts = [(float(x), float(y)) for x, y in pontos]
    if len(pts) < 2:
        return pts, None
    q, p = pts[-2], pts[-1]
    d = (p[0] - q[0], p[1] - q[1])
    ld = math.hypot(*d)
    if ld < 1e-9:
        return pts, None
    melhor: tuple[float, Ponto, int] | None = None
    for k, (eixo, b) in enumerate(vigas):
        for a, c in zip(eixo, eixo[1:]):
            e = (c[0] - a[0], c[1] - a[1])
            le = math.hypot(*e)
            if le < 1e-9:
                continue
            # ângulo entre os eixos: |cos| ≤ sen(ANGULO) ⇔ a até ANGULO de 90°
            if abs(d[0] * e[0] + d[1] * e[1]) / (ld * le) > math.sin(math.radians(ANGULO_GRAUS)):
                continue
            # distância do clique à reta do eixo: |e × (p − a)| / |e|
            dist = abs(e[0] * (p[1] - a[1]) - e[1] * (p[0] - a[0])) / le
            if dist > b / 2 + FOLGA_M:
                continue
            ts = _intersecao(q, d, a, e)
            if ts is None:
                continue
            t, s = ts
            if not 0.0 <= s <= 1.0 or t * ld < 1e-6:     # fora do trecho, ou a viga nova sem comprimento
                continue
            alvo = (a[0] + s * e[0], a[1] + s * e[1])
            if melhor is None or dist < melhor[0]:
                melhor = (dist, alvo, k)
    if melhor is None:
        return pts, None
    pts[-1] = melhor[1]
    return pts, melhor[2]
