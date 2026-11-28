"""Traçado das marcações da vista 3D na tela (thread «Visualizador 3D», 27/11/2026, como as do Trimble Connect).

Sem Qt e sem VTK: recebe pontos já projetados na tela (pixels, y para cima como no VTK) e devolve polilinhas.
- nuvem de revisão: arcos para fora em volta do retângulo de dois cantos, como a nuvem do CAD (REVCLOUD);
- ponta da seta: as duas abas da ponta, em V;
- chamada do texto: a linha do ponto apontado até o texto e o sublinhado sob o texto.
"""
from __future__ import annotations

import math

ARCO_NUVEM_PX = 14.0          # comprimento de cada arco da nuvem na tela (corda), px
TAMANHO_PONTA_PX = 12.0       # comprimento de cada aba da ponta da seta, px
ANGULO_PONTA = math.radians(25.0)
PONTOS_POR_ARCO = 8


def nuvem(a, b, corda: float = ARCO_NUVEM_PX) -> list[tuple[float, float]]:
    """Polilinha fechada (o último ponto repete o primeiro) da nuvem em volta do retângulo de cantos `a` e `b`.

    Cada lado é dividido em n trechos iguais com corda ≤ `corda`; em cada trecho, meio círculo com o trecho por
    diâmetro, para fora do retângulo. Retângulo degenerado (largura ou altura nula) devolve [].
    """
    x0, x1 = sorted((float(a[0]), float(b[0])))
    y0, y1 = sorted((float(a[1]), float(b[1])))
    if x1 - x0 <= 0.0 or y1 - y0 <= 0.0:
        return []
    cantos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]          # anti-horário: o lado de fora fica à direita
    pontos: list[tuple[float, float]] = []
    for i in range(4):
        p, q = cantos[i], cantos[(i + 1) % 4]
        comprimento = math.dist(p, q)
        n = max(1, math.ceil(comprimento / corda - 1e-9))
        ux, uy = (q[0] - p[0]) / comprimento, (q[1] - p[1]) / comprimento
        fx, fy = uy, -ux                                          # normal para fora (à direita do sentido)
        r = comprimento / n / 2.0
        for k in range(n):
            cx = p[0] + ux * r * (2 * k + 1)
            cy = p[1] + uy * r * (2 * k + 1)
            for j in range(PONTOS_POR_ARCO + (1 if (i == 3 and k == n - 1) else 0)):
                t = math.pi * j / PONTOS_POR_ARCO                 # de −u (começo do trecho) a +u, passando por fora
                pontos.append((cx - ux * r * math.cos(t) + fx * r * math.sin(t),
                               cy - uy * r * math.cos(t) + fy * r * math.sin(t)))
    return pontos


def ponta_seta(inicio, fim, tamanho: float = TAMANHO_PONTA_PX,
               angulo: float = ANGULO_PONTA) -> tuple[tuple[float, float], tuple[float, float]]:
    """As pontas das duas abas da seta que aponta para `fim`: cada aba sai do fim, volta `tamanho` px na direção do
    início, aberta de `angulo` para cada lado. Seta de comprimento nulo devolve as duas abas sobre o fim."""
    dx, dy = float(fim[0]) - float(inicio[0]), float(fim[1]) - float(inicio[1])
    n = math.hypot(dx, dy)
    if n == 0.0:
        return (tuple(fim), tuple(fim))
    vx, vy = -dx / n, -dy / n                                     # do fim para o início
    abas = []
    for s in (1.0, -1.0):
        c, sn = math.cos(s * angulo), math.sin(s * angulo)
        abas.append((float(fim[0]) + tamanho * (vx * c - vy * sn), float(fim[1]) + tamanho * (vx * sn + vy * c)))
    return abas[0], abas[1]


def chamada_texto(ancora, texto_em, largura_texto: float) -> tuple[list[tuple[float, float]], tuple[float, float],
                                                                     str]:
    """Chamada do texto: (polilinha da âncora ao sublinhado e ao longo dele, canto de baixo do texto, alinhamento).

    O texto fica sobre um sublinhado de `largura_texto` px que começa em `texto_em`; se o texto está à esquerda da
    âncora, o sublinhado vai para a esquerda (o texto termina em `texto_em`), como no Trimble, e a linha da chamada
    chega sempre à ponta do sublinhado mais perto da âncora."""
    tx, ty = float(texto_em[0]), float(texto_em[1])
    if tx >= float(ancora[0]):
        return [tuple(ancora), (tx, ty), (tx + largura_texto, ty)], (tx, ty), "esquerda"
    return [tuple(ancora), (tx, ty), (tx - largura_texto, ty)], (tx - largura_texto, ty), "esquerda"
