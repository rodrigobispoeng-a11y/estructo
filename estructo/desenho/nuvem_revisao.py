"""Traçado da nuvem de revisão no formato do BricsCAD (REVCLOUD, estilo caligrafia), pedido do Eng. Rodrigo de
20/12/2026 com a figura da ajuda do BricsCAD: os arcos entram no retângulo (as pontas ficam para fora, nos cantos e
entre os arcos) e cada arco é grosso no começo e afina até o fim, no sentido horário.

Sem Qt: devolve a polilinha do DXF (x, y, largura inicial, largura final, bulge) e os contornos preenchidos dos arcos
(para a tela, que não desenha largura variável com a caneta). Coordenadas com y para cima (DXF, papel e cena da planta).

Geometria (cálculo manual, conferido em tests/test_nuvem_revisao.py): o arco sobre a corda c com bulge b tem ângulo
θ = 4·atan(b), raio r = c / (2·sen(θ/2)) e flecha s = b·c/2. No sentido horário, bulge positivo (arco anti-horário) põe
o arco à direita do sentido do percurso, isto é, para dentro do retângulo.
"""
from __future__ import annotations

import math

BOJO = 0.5                  # bulge de cada arco: flecha = 1/4 da corda (a figura do BricsCAD tem ~0,24)
LARGURA_INICIO = 0.06       # largura no começo do arco, fração da corda (na figura ~0,045 a 0,06)
LARGURA_FIM = 0.01          # largura no fim do arco (o traço fino), fração da corda
PONTOS_POR_ARCO = 12


def _retangulo(a, b):
    x0, x1 = sorted((float(a[0]), float(b[0])))
    y0, y1 = sorted((float(a[1]), float(b[1])))
    return x0, y0, x1, y1


def cordas(a, b, corda: float, arredondar: bool = True) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """As cordas dos arcos, no sentido horário a partir do canto de baixo à esquerda (subindo pelo lado esquerdo).
    Cada lado é dividido em n trechos iguais: n = round(lado/corda) (ou o teto, com `arredondar` falso), ao menos 1.
    Retângulo sem largura ou sem altura não tem nuvem."""
    x0, y0, x1, y1 = _retangulo(a, b)
    if x1 - x0 <= 1e-12 or y1 - y0 <= 1e-12 or corda <= 0.0:
        return []
    cantos = [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]             # horário com y para cima
    saida = []
    for i in range(4):
        p, q = cantos[i], cantos[(i + 1) % 4]
        lado = math.dist(p, q)
        n = max(1, round(lado / corda) if arredondar else math.ceil(lado / corda - 1e-9))
        for k in range(n):
            saida.append(((p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n),
                          (p[0] + (q[0] - p[0]) * (k + 1) / n, p[1] + (q[1] - p[1]) * (k + 1) / n)))
    return saida


def pontos_dxf(a, b, corda: float, bojo: float = BOJO, inicio: float = LARGURA_INICIO,
               fim: float = LARGURA_FIM) -> list[tuple[float, float, float, float, float]]:
    """(x, y, largura inicial, largura final, bulge) da LWPOLYLINE fechada (formato «xyseb» do ezdxf): um vértice
    por arco, com a largura da caligrafia proporcional à corda de cada arco."""
    saida = []
    for p, q in cordas(a, b, corda):
        c = math.dist(p, q)
        saida.append((p[0], p[1], inicio * c, fim * c, bojo))
    return saida


def _arco(p, q, bojo: float, n: int):
    """Centro, raio e os ângulos (de p a q) do arco de bulge `bojo` sobre a corda p→q."""
    c = math.dist(p, q)
    teta = 4.0 * math.atan(bojo)
    r = c / (2.0 * math.sin(teta / 2.0))
    ux, uy = (q[0] - p[0]) / c, (q[1] - p[1]) / c
    dx, dy = uy, -ux                                              # à direita do percurso (para dentro, no horário)
    s = bojo * c / 2.0
    mx, my = (p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0
    cx, cy = mx + dx * (s - r), my + dy * (s - r)
    raios = []
    for j in range(n + 1):
        phi = -teta / 2.0 + teta * j / n
        raios.append((ux * math.sin(phi) + dx * math.cos(phi), uy * math.sin(phi) + dy * math.cos(phi)))
    return (cx, cy), r, raios


def linha_media(a, b, corda: float, bojo: float = BOJO, pontos_por_arco: int = PONTOS_POR_ARCO
                ) -> list[tuple[float, float]]:
    """Polilinha fechada (o último ponto repete o primeiro) pelo eixo dos arcos, para quem desenha com caneta fixa."""
    pontos: list[tuple[float, float]] = []
    for p, q in cordas(a, b, corda, arredondar=False):
        (cx, cy), r, raios = _arco(p, q, bojo, pontos_por_arco)
        pontos += [(cx + r * vx, cy + r * vy) for vx, vy in raios[:-1]]
    if pontos:
        pontos.append(pontos[0])
    return pontos


def contornos_caligrafia(a, b, corda: float, bojo: float = BOJO, inicio: float = LARGURA_INICIO,
                         fim: float = LARGURA_FIM, pontos_por_arco: int = PONTOS_POR_ARCO
                         ) -> list[list[tuple[float, float]]]:
    """Um polígono fechado por arco: a faixa de largura inicio·c no começo a fim·c no fim, centrada no arco (a
    mesma figura que a LWPOLYLINE de `pontos_dxf` com larguras desenha no CAD)."""
    saida = []
    for p, q in cordas(a, b, corda):
        c = math.dist(p, q)
        (cx, cy), r, raios = _arco(p, q, bojo, pontos_por_arco)
        fora, dentro = [], []
        for j, (vx, vy) in enumerate(raios):
            w = (inicio + (fim - inicio) * j / pontos_por_arco) * c / 2.0
            fora.append((cx + (r + w) * vx, cy + (r + w) * vy))
            dentro.append((cx + (r - w) * vx, cy + (r - w) * vy))
        saida.append(fora + dentro[::-1])
    return saida
