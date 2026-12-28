"""A boca de lobo do tubo que chega em outro tubo redondo (MET.34b, pedido do Eng. Rodrigo de 25/12/2026). Sem Qt.

Cada geratriz do tubo que chega para onde ela encontra o cilindro do outro. O corte é o da serra ou do maçarico perpendicular à parede: vale o
ponto da espessura que toca primeiro, e o resto fica aberto para a solda. A boca guarda (ponto do eixo do outro tubo, direção dele, raio); o
corte reto da ligação passa pela geratriz mais comprida, que é o comprimento da peça na fábrica.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.modelo.perfis_metalicos import raios

NA_PAREDE = 5                    # pontos da espessura em que se procura o toque
PASSO = 8                        # partes em que se divide cada face do tubo retangular
SEM_FOLGA = 1.0 + 1e-6           # o tubo do mesmo diâmetro encosta de lado; o arredondamento não pode tirá-lo do cilindro


class ForaDoTubo(ValueError):
    pass


def adensada(secao) -> list[tuple[float, float]]:
    """O contorno com os lados compridos divididos, para a curva aparecer também nas faces planas."""
    pontos = [tuple(map(float, p)) for p in secao]
    lado = max(max(abs(u), abs(v)) for u, v in pontos)
    saida = []
    for (u0, v0), (u1, v1) in zip(pontos, [*pontos[1:], pontos[0]]):
        n = max(1, min(PASSO, math.ceil(math.hypot(u1 - u0, v1 - v0) / lado * PASSO / 1.2 - 1e-9)))
        saida += [(u0 + (u1 - u0) * k / n, v0 + (v1 - v0) * k / n) for k in range(n)]
    return saida


def ate_o_cilindro(pontos, fora, boca) -> np.ndarray:
    """Quanto anda cada ponto, na direção `fora`, até a superfície do cilindro (negativo: já entrou). `ForaDoTubo` quando algum passa ao lado."""
    o, eixo, raio = (np.asarray(boca[0], float), np.asarray(boca[1], float), float(boca[2]))
    w = np.asarray(pontos, float) - o
    fora = np.asarray(fora, float)
    d = fora - (fora @ eixo) * eixo
    w = w - np.outer(w @ eixo, eixo)
    a = float(d @ d)
    if a < 1e-9:
        raise ForaDoTubo("o tubo corre ao longo do outro")
    b = w @ d
    longe2 = np.maximum((w * w).sum(1) - b * b / a, 0.0)         # o quadrado da distância da geratriz ao eixo do outro
    if float(longe2.max()) > (raio * SEM_FOLGA) ** 2:
        raise ForaDoTubo("o tubo que chega passa ao lado do outro")
    return (-b - np.sqrt(np.maximum(a * (raio * raio - longe2), 0.0))) / a


def recuos(perfil, uv, ponta, largura, altura, fora, boca, k: float = 0.001) -> np.ndarray:
    """O que cada ponto (u, v) do contorno, de fora ou do furo, anda da seção que passa em `ponta` até o corte. `k`: da unidade do catálogo, mm, para a das medidas."""
    # o ponto de fora e o de dentro da parede, na perpendicular dela: no canto do tubo retangular, na direção do centro do arco
    uv, r = np.asarray(uv, float).reshape(-1, 2), raios(perfil)[1] * 1000
    miolo = np.array([0.0, 0.0] if perfil.forma == "TC" else [perfil.b / 2 - r, perfil.h / 2 - r]) * k
    r = (perfil.b / 2 if perfil.forma == "TC" else r) * k
    centro = np.clip(uv, -miolo, miolo)
    sai = (uv - centro) / np.linalg.norm(uv - centro, axis=1)[:, None]
    if perfil.forma == "TC":
        uv, de_dentro = centro + r * sai, centro + (r - perfil.tw * k) * sai
    else:                                                    # o ponto no plano da face fica nela até a quina viva: é como o papel do gabarito a abre
        meia, t = np.array([perfil.b, perfil.h]) / 2 * k, np.array([perfil.tw, perfil.tf]) * k
        na_face = (np.abs(uv) > meia - 1e-6 * k).any(axis=1)[:, None]
        uv, de_dentro = np.where(na_face, uv, centro + r * sai), np.where(na_face, np.clip(uv, t - meia, meia - t), centro + (r - perfil.tw * k) * sai)
    base = np.array([largura, altura], float)
    tocam = [ate_o_cilindro(np.asarray(ponta, float) + (uv + t * (de_dentro - uv)) @ base, fora, boca) for t in np.linspace(0.0, 1.0, NA_PAREDE)]
    return np.min(tocam, axis=0)


def serve(perfil, inicio, fim, boca, desvio: float = 0.0) -> bool:
    """Se o tubo de eixo `inicio` a `fim` (m) ainda chega inteiro no cilindro da boca gravada: o perfil trocado à mão pode não caber mais nele, ou nem
    ser tubo. O retangular conta com a diagonal. `desvio`: m, o deslocamento lateral do tubo."""
    if perfil is None or perfil.forma not in ("TC", "TR"):
        return False
    o, eixo, raio = np.asarray(boca[0], float), np.asarray(boca[1], float), float(boca[2])
    a = np.asarray(inicio, float)
    normal = np.cross(np.asarray(fim, float) - a, eixo)
    n = float(np.linalg.norm(normal))
    if n < 1e-6:
        return False
    meia = (perfil.b / 2 if perfil.forma == "TC" else math.hypot(perfil.b, perfil.h) / 2) / 1000
    return abs(float((o - a) @ normal)) / n + meia + abs(desvio) <= raio * SEM_FOLGA


def recuo_medio(secao, andam) -> float:
    """A média ao longo do contorno, para o volume da parede cortada."""
    lados = [math.dist(a, b) for a, b in zip(secao, [*secao[1:], secao[0]])]
    return sum(c * (a + b) / 2 for c, a, b in zip(lados, andam, [*andam[1:], andam[0]])) / sum(lados)
