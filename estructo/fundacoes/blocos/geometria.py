"""Geometria plana do bloco: integrais de polígono, recorte por semiplano e divisão da seção do pilar. Sem Qt; m.

Integrais de polígono simples pelos vértices (teorema de Green; fórmulas clássicas de área, momentos estáticos e de
inércia, p. ex. Steger, *On the calculation of arbitrary moments of polygons*, 1996). Recorte por semiplano de
Sutherland e Hodgman (1974), que vale para polígono qualquer recortado por um semiplano (as integrais continuam
corretas mesmo quando o recorte deixa arestas sobrepostas).
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Integrais:
    """∫dA, ∫x dA, ∫y dA, ∫x² dA, ∫y² dA, ∫xy dA (em relação à origem dos pontos)."""
    a: float
    sx: float
    sy: float
    ixx: float
    iyy: float
    ixy: float

    @property
    def centroide(self) -> tuple[float, float]:
        return self.sx / self.a, self.sy / self.a


def integrais(poligono) -> Integrais:
    """Integrais de um polígono simples; o sinal é corrigido para área positiva (qualquer sentido de percurso)."""
    a = sx = sy = ixx = iyy = ixy = 0.0
    n = len(poligono)
    for k in range(n):
        x0, y0 = poligono[k]
        x1, y1 = poligono[(k + 1) % n]
        c = x0 * y1 - x1 * y0
        a += c
        sx += (x0 + x1) * c
        sy += (y0 + y1) * c
        ixx += (x0 * x0 + x0 * x1 + x1 * x1) * c
        iyy += (y0 * y0 + y0 * y1 + y1 * y1) * c
        ixy += (x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) * c
    s = 1.0 if a >= 0 else -1.0
    return Integrais(s * a / 2, s * sx / 6, s * sy / 6, s * ixx / 12, s * iyy / 12, s * ixy / 24)


def recortar(poligono, nx: float, ny: float, c: float) -> list[tuple[float, float]]:
    """Parte do polígono com nx·x + ny·y ≤ c (Sutherland–Hodgman com um semiplano)."""
    saida = []
    n = len(poligono)
    for k in range(n):
        p, q = poligono[k], poligono[(k + 1) % n]
        fp, fq = nx * p[0] + ny * p[1] - c, nx * q[0] + ny * q[1] - c
        if fp <= 0:
            saida.append(p)
        if (fp < 0 < fq) or (fq < 0 < fp):
            t = fp / (fp - fq)
            saida.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return saida


def eixos_principais(poligono) -> tuple[tuple[float, float], float]:
    """(centroide, ângulo do eixo principal 1 em rad, o de maior extensão quando a seção é simétrica)."""
    g = integrais(poligono)
    cx, cy = g.centroide
    ixx = g.ixx - g.a * cx * cx          # ∫x² em relação ao centroide
    iyy = g.iyy - g.a * cy * cy
    ixy = g.ixy - g.a * cx * cy
    # seção sem direção principal (quadrado, círculo, polígono regular: ixx = iyy e ixy = 0): os eixos do bloco. Sem
    # essa tolerância, o arredondamento decidia o ângulo (0° ou 45°, conforme a posição do quadrado; D-247)
    if abs(ixy) <= 1e-9 * (ixx + iyy) and abs(ixx - iyy) <= 1e-9 * (ixx + iyy):
        return (cx, cy), 0.0
    ang = 0.5 * math.atan2(2 * ixy, ixx - iyy)   # direção de maior ∫u² (maior "comprimento")
    return (cx, cy), ang


def _dimensoes(poligono) -> tuple[float, float]:
    """Maior e menor dimensão do polígono nos seus eixos principais."""
    (cx, cy), ang = eixos_principais(poligono)
    c, s = math.cos(ang), math.sin(ang)
    u = [(x - cx) * c + (y - cy) * s for x, y in poligono]
    v = [-(x - cx) * s + (y - cy) * c for x, y in poligono]
    a, b = max(u) - min(u), max(v) - min(v)
    return (a, b) if a >= b else (b, a)


def dividir_secao(poligono, razao_parede: float = 5.0, passo_parede: float = 2.5,
                  secao=None) -> list[list[tuple[float, float]]]:
    """Divide a seção do pilar em sub-regiões (D-204, hipótese): quartos pelos eixos principais; se a dimensão maior
    passar de `razao_parede` vezes a menor (pilar parede), faixas ao longo do eixo maior com comprimento até
    `passo_parede` vezes a menor, cada uma dividida em duas pelo eixo menor.

    D-1890 (11/12/2026, OBRA-1, bloco de 4 pilares): `poligono` pode ser só a parte comprimida ou tracionada da seção
    (`secao`, a seção inteira do pilar). Uma lasca fina (linha neutra rente à face) não é pilar parede: o critério e o
    passo das faixas vêm da seção inteira. Antes a lasca de 0,30 × 0,003 m virava ~50 faixas, a treliça passava de 11 mil
    barras e uma combinação levava minutos (processamento da obra parado no bloco)."""
    (cx, cy), ang = eixos_principais(poligono)
    c, s = math.cos(ang), math.sin(ang)
    u = [(x - cx) * c + (y - cy) * s for x, y in poligono]
    comp, larg = _dimensoes(poligono)
    if secao is not None:
        _, larg_secao = _dimensoes(secao)
        larg = max(larg, larg_secao)
    n1 = 2
    if larg > 0 and comp / larg > razao_parede:
        n1 = max(2, math.ceil(comp / (passo_parede * larg)))
    cortes = [min(u) + k * (max(u) - min(u)) / n1 for k in range(1, n1)]
    faixas, resto = [], list(poligono)
    for cu in cortes:                      # u ≤ cu  ⇔  c·x + s·y ≤ cu + c·cx + s·cy
        lim = cu + c * cx + s * cy
        faixas.append(recortar(resto, c, s, lim))
        resto = recortar(resto, -c, -s, -lim)
    faixas.append(resto)
    partes = []
    for f in faixas:
        for sinal in (1.0, -1.0):          # v ≤ 0 e v ≥ 0
            lim = -s * cx + c * cy
            p = recortar(f, sinal * -s, sinal * c, sinal * lim)
            if len(p) >= 3 and integrais(p).a > 1e-12:
                partes.append(p)
    return partes
