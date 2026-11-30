"""Seleção por área na vista 3D (fatia 4 do 3D estilo Trimble, 28/11/2026). Sem Qt e sem VTK.

Como no Trimble Connect e nos CAD: arrastando da esquerda para a direita é a janela (entra só o que fica inteiro dentro
do retângulo); da direita para a esquerda é o cruzamento (entra o que toca o retângulo). Os vértices de cada prisma
(contorno no fundo e no topo) vão para a tela pela matriz da câmera (mundo → coordenadas normalizadas, −1 a 1) e o
teste é feito em pixels:
- janela: todos os vértices projetados dentro do retângulo;
- cruzamento: o fecho convexo dos vértices projetados intersecta o retângulo (teorema do eixo separador, para dois
  polígonos convexos: são disjuntos se e só se existe um eixo, normal a uma aresta de um deles, em que as projeções
  não se sobrepõem — Gottschalk, Lin e Manocha, «OBBTree», SIGGRAPH 1996, seção 4).
Ponto atrás da câmera (w ≤ 0) não tem projeção: na janela o prisma não entra; no cruzamento contam os outros vértices.
"""
from __future__ import annotations

from typing import Iterable

import numpy as np

JANELA, CRUZAMENTO = "janela", "cruzamento"


def modo_do_arrasto(x_inicio: float, x_fim: float) -> str:
    """Da esquerda para a direita: janela; da direita para a esquerda: cruzamento."""
    return JANELA if x_fim >= x_inicio else CRUZAMENTO


def vertices_do_prisma(p) -> np.ndarray:
    """Os vértices do contorno no fundo e no topo (n × 3), em m."""
    base = np.asarray(p.contorno, dtype=np.float64)[:, :2]
    fundo = np.column_stack([base, np.full(len(base), p.z0)])
    topo = np.column_stack([base, np.full(len(base), p.z1)])
    return np.vstack([fundo, topo])


def projetar(pontos: np.ndarray, matriz: np.ndarray, largura: float, altura: float) -> tuple[np.ndarray, np.ndarray]:
    """Pixels (x para a direita, y para cima, como o VTK) dos pontos e a máscara dos que estão à frente da câmera.
    `matriz`: 4 × 4, mundo → coordenadas normalizadas homogêneas (a «composite projection» da câmera)."""
    h = np.column_stack([pontos, np.ones(len(pontos))]) @ np.asarray(matriz, dtype=np.float64).T
    w = h[:, 3]
    frente = w > 1e-12
    seguro = np.where(frente, w, 1.0)
    x = (h[:, 0] / seguro + 1.0) * 0.5 * largura
    y = (h[:, 1] / seguro + 1.0) * 0.5 * altura
    return np.column_stack([x, y]), frente


def retangulo(a, b) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) com x0 ≤ x1 e y0 ≤ y1, de dois cantos quaisquer."""
    return min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])


def fecho_convexo(pontos: np.ndarray) -> np.ndarray:
    """Fecho convexo 2D (cadeia monótona de Andrew, 1979), anti-horário, sem pontos repetidos."""
    pts = sorted({(float(x), float(y)) for x, y in pontos})
    if len(pts) <= 2:
        return np.asarray(pts, dtype=np.float64).reshape(-1, 2)

    def giro(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    baixo, cima = [], []
    for p in pts:
        while len(baixo) >= 2 and giro(baixo[-2], baixo[-1], p) <= 0:
            baixo.pop()
        baixo.append(p)
    for p in reversed(pts):
        while len(cima) >= 2 and giro(cima[-2], cima[-1], p) <= 0:
            cima.pop()
        cima.append(p)
    return np.asarray(baixo[:-1] + cima[:-1], dtype=np.float64)


def _separados(poligono: np.ndarray, outro: np.ndarray) -> bool:
    """Algum eixo normal a uma aresta de `poligono` separa as projeções dos dois."""
    n = len(poligono)
    for i in range(n):
        a, b = poligono[i], poligono[(i + 1) % n]
        eixo = np.array([a[1] - b[1], b[0] - a[0]])
        if not eixo.any():
            continue
        p1, p2 = poligono @ eixo, outro @ eixo
        if p1.max() < p2.min() or p2.max() < p1.min():
            return True
    return False


def cruza(pixels: np.ndarray, ret) -> bool:
    """O fecho convexo dos pontos intersecta o retângulo (borda conta)."""
    if not len(pixels):
        return False
    x0, y0, x1, y1 = ret
    caixa = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], dtype=np.float64)
    fecho = fecho_convexo(pixels)
    if len(fecho) == 1:
        x, y = fecho[0]
        return x0 <= x <= x1 and y0 <= y <= y1
    if len(fecho) == 2:                     # segmento: vira um polígono degenerado; os eixos da caixa e o do segmento
        a, b = fecho
        fecho = np.array([a, b, b + 1e-9 * np.array([b[1] - a[1], a[0] - b[0]])])
    return not (_separados(caixa, fecho) or _separados(fecho, caixa))


def dentro(pixels: np.ndarray, ret) -> bool:
    x0, y0, x1, y1 = ret
    return bool(len(pixels)) and bool(np.all((pixels[:, 0] >= x0) & (pixels[:, 0] <= x1)
                                             & (pixels[:, 1] >= y0) & (pixels[:, 1] <= y1)))


def escolher_por_area(grupos: dict[str, Iterable], matriz, largura: float, altura: float, ret,
                      modo: str = JANELA) -> list[str]:
    """As chaves cujos prismas a área pega. `grupos`: chave (peça ou elemento) → prismas dela. Na janela, todos os
    prismas da chave têm de ficar inteiros dentro; no cruzamento, basta um tocar."""
    if modo not in (JANELA, CRUZAMENTO):
        raise ValueError(f"modo desconhecido: {modo}")
    saida = []
    for chave, prismas in grupos.items():
        prismas = list(prismas)
        if not prismas:
            continue
        pts = np.vstack([vertices_do_prisma(p) for p in prismas])
        pix, frente = projetar(pts, matriz, largura, altura)
        if modo == JANELA:
            if frente.all() and dentro(pix, ret):
                saida.append(chave)
        elif frente.any() and cruza(pix[frente], ret):
            saida.append(chave)
    return sorted(saida)
