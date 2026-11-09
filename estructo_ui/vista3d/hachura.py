"""Ladrilho da hachura da seção cortada (I.6c, VIS-06). Só numpy: a imagem vira textura repetida no VTK.

O ladrilho cobre `periodo(hachura)` espaçamentos do modelo em cada direção; as linhas encostam nas bordas do jeito
certo para o padrão continuar sem emenda quando o ladrilho se repete (a diagonal vai de canto a canto).
"""
from __future__ import annotations

import numpy as np

LADO = 64            # px do ladrilho
ESPESSURA = 0.09     # fração do período ocupada pela linha


def periodo(hachura: str) -> int:
    """Quantos espaçamentos o ladrilho cobre (o concreto usa um ladrilho maior, para não ficar repetitivo)."""
    return 4 if hachura == "Concreto" else 1


def mascara(hachura: str, lado: int = LADO) -> np.ndarray:
    """(lado, lado) bool: True onde a hachura pinta. Linha 0 da imagem = v mínimo (como a textura do VTK)."""
    j, i = np.meshgrid(np.arange(lado), np.arange(lado))
    u = (j + 0.5) / lado
    v = (i + 0.5) / lado

    def faixa(t):                    # distância periódica até a linha t ≡ 0
        r = np.mod(t, 1.0)
        return np.minimum(r, 1.0 - r) < ESPESSURA / 2

    if hachura == "Sem hachura":
        return np.zeros((lado, lado), dtype=bool)
    if hachura == "Diagonal":
        return faixa(u - v)
    if hachura == "Diagonal cruzada":
        return faixa(u - v) | faixa(u + v)
    if hachura == "Horizontal":
        return faixa(v)
    if hachura == "Vertical":
        return faixa(u)
    if hachura == "Concreto":
        # pontos e pequenos triângulos espalhados (convenção de desenho do concreto), sempre os mesmos
        rng = np.random.default_rng(6118)
        m = np.zeros((lado, lado), dtype=bool)
        for x, y in rng.uniform(0, 1, (40, 2)):
            du = np.minimum(np.abs(u - x), 1 - np.abs(u - x))
            dv = np.minimum(np.abs(v - y), 1 - np.abs(v - y))
            m |= du * du + dv * dv < 0.018 ** 2
        for x, y in rng.uniform(0, 1, (8, 2)):
            du = np.mod(u - x + 0.5, 1.0) - 0.5
            dv = np.mod(v - y + 0.5, 1.0) - 0.5
            dentro = (dv > -0.045) & (dv < 0.045 - 1.2 * np.abs(du)) & (np.abs(du) < 0.075)
            borda = dentro & ~((dv > -0.025) & (dv < 0.022 - 1.2 * np.abs(du)) & (np.abs(du) < 0.05))
            m |= borda
        return m
    raise ValueError(f"hachura desconhecida: {hachura}")


def imagem(hachura: str, fundo, linha, lado: int = LADO) -> np.ndarray:
    """(lado, lado, 3) uint8: cor de preenchimento com a hachura por cima."""
    m = mascara(hachura, lado)
    img = np.empty((lado, lado, 3), dtype=np.uint8)
    img[:] = np.round(np.asarray(fundo, dtype=np.float64) * 255).astype(np.uint8)
    img[m] = np.round(np.asarray(linha, dtype=np.float64) * 255).astype(np.uint8)
    return img
