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


# --- seleção e edição das marcações (pedido do Eng. Rodrigo de 04/12/2026: «selecionar anotações e nuvens de revisão na
# vista 3D, para deletar, ou mudar a posição»). Mesmas regras da planta: o clique pega a linha a até `FOLGA_TRACO_PX`;
# o grip pega a até `FOLGA_GRIP_PX` do centro (estructo_ui/desenho2d/grips.py: GRIP_PX / 2 + 2).
FOLGA_TRACO_PX = 6.0
FOLGA_GRIP_PX = 9 / 2 + 2


def distancia_segmento(p, a, b) -> float:
    """Distância (px) do ponto `p` ao segmento `ab` (projeção limitada às pontas)."""
    ax, ay, bx, by = float(a[0]), float(a[1]), float(b[0]), float(b[1])
    dx, dy = bx - ax, by - ay
    n2 = dx * dx + dy * dy
    t = 0.0 if n2 == 0.0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / n2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def distancia_tracos(p, tracos) -> float:
    """Menor distância (px) do ponto às polilinhas; um ponto solto conta como polilinha de um ponto. Sem traço: ∞."""
    melhor = math.inf
    for traco in tracos:
        if len(traco) == 1:
            melhor = min(melhor, math.dist(p, traco[0]))
        for a, b in zip(traco, traco[1:]):
            melhor = min(melhor, distancia_segmento(p, a, b))
    return melhor


def grips(tipo: str, tela) -> list[tuple[tuple[float, float], tuple[tuple[int, int], ...]]]:
    """Os grips da marcação selecionada: (posição na tela, alvos), com cada alvo (índice do ponto, eixo 0 = x ou 1 = y)
    que o arrasto do grip move.

    - Nuvem: os quatro cantos do retângulo dos dois pontos; o canto (x de b, y de a) move o x de b e o y de a, etc.;
    - Seta, Linha e Texto: um grip em cada ponto (início e fim; no texto, a ponta da chamada e o texto);
    - Desenho livre: sem grip (o traço só se move inteiro)."""
    if tipo == "Desenho" or len(tela) != 2:
        return []
    (ax, ay), (bx, by) = tela
    if tipo == "Nuvem":
        return [((ax, ay), ((0, 0), (0, 1))), ((bx, ay), ((1, 0), (0, 1))),
                ((bx, by), ((1, 0), (1, 1))), ((ax, by), ((0, 0), (1, 1)))]
    return [((ax, ay), ((0, 0), (0, 1))), ((bx, by), ((1, 0), (1, 1)))]


def todos_os_alvos(n: int) -> tuple[tuple[int, int], ...]:
    """Os alvos do arrasto da marcação inteira: os dois eixos de todos os `n` pontos."""
    return tuple((i, e) for i in range(n) for e in (0, 1))


def grip_no_ponto(p, lista, folga: float = FOLGA_GRIP_PX) -> int | None:
    """Índice do grip que o clique em `p` pega (o mais perto, a até `folga` px nas duas direções), ou None."""
    achados = [(math.dist(p, pos), k) for k, (pos, _alvos) in enumerate(lista)
               if abs(p[0] - pos[0]) <= folga and abs(p[1] - pos[1]) <= folga]
    return min(achados)[1] if achados else None


def arrastar(tela, alvos, dx: float, dy: float) -> list[tuple[float, float]]:
    """Os pontos na tela depois do arrasto (dx, dy) px: só os eixos dos `alvos` andam."""
    novos = [[float(x), float(y)] for x, y in tela]
    for i, eixo in alvos:
        novos[i][eixo] += dx if eixo == 0 else dy
    return [(x, y) for x, y in novos]
