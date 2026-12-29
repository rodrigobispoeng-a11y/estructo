"""A boca de lobo do perfil que chega em um tubo redondo (MET.34b, pedido do Eng. Rodrigo de 25/12/2026). Sem Qt.

Cada geratriz do tubo que chega para onde ela encontra o cilindro do outro. O corte é o da serra ou do maçarico perpendicular à parede: vale o
ponto da espessura que toca primeiro, e o resto fica aberto para a solda. A boca guarda (ponto do eixo do outro tubo, direção dele, raio); o
corte reto da ligação passa pela geratriz mais comprida, que é o comprimento da peça na fábrica. No perfil aberto (MET.25s: I, H, U e Ue) cada
ponto do contorno vai até o cilindro: na viga em esquadro com o pilar, o corte da mesa e o da alma já saem perpendiculares à chapa.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.modelo.perfis_metalicos import raios

NA_PAREDE = 5                    # pontos da espessura em que se procura o toque
NA_LARGURA = 16                  # e a largura do perfil aberto
PASSO = 8                        # partes em que se divide cada face do tubo retangular
DE_TUBO = ("TC", "TR")
QUE_CHEGAM = (*DE_TUBO, "I", "U", "Ue")
NA_ALMA = 0.5                    # mm: o que a curva pode sair da reta na altura do perfil aberto, que se corta só na largura
SEM_FOLGA = 1.0 + 1e-6           # o tubo do mesmo diâmetro encosta de lado; o arredondamento não pode tirá-lo do cilindro


class ForaDoTubo(ValueError):
    pass


def adensada(secao, forma: str) -> list[tuple[float, float]]:
    """O contorno com os lados compridos divididos, para a curva aparecer também nas faces planas. No perfil aberto, nas mesmas larguras por cima e por baixo da mesa: a ponta dela sai em
    faixas de borda a borda da espessura."""
    pontos = [tuple(map(float, p)) for p in secao]
    if forma not in DE_TUBO:
        return _nas_larguras(pontos)
    lado = max(max(abs(u), abs(v)) for u, v in pontos)
    saida = []
    for (u0, v0), (u1, v1) in zip(pontos, [*pontos[1:], pontos[0]]):
        n = max(1, min(PASSO, math.ceil(math.hypot(u1 - u0, v1 - v0) / lado * PASSO / 1.2 - 1e-9)))
        saida += [(u0 + (u1 - u0) * k / n, v0 + (v1 - v0) * k / n) for k in range(n)]
    return saida


def larguras(pontos) -> list[float]:
    """As das quinas e, entre elas, as que dividem a largura toda em partes iguais."""
    todos = sorted({u for u, _v in pontos})
    perto = 1e-4 * (todos[-1] - todos[0])                    # os dois lados do perfil saem com o mesmo ponto a menos do arredondamento
    us = [u for k, u in enumerate(todos) if not k or u - todos[k - 1] > perto]
    a, passo = us[0], (us[-1] - us[0]) / NA_LARGURA
    novas = []
    for k in range(1, NA_LARGURA):
        u = a + k * passo
        if min(abs(u - x) for x in us) > passo / 4:
            novas.append(u)
    return sorted([*us, *novas])


def _nas_larguras(pontos) -> list[tuple[float, float]]:
    us, saida = larguras(pontos), []
    perto = 1e-4 * (us[-1] - us[0])
    for (u0, v0), (u1, v1) in zip(pontos, [*pontos[1:], pontos[0]]):
        saida.append((u0, v0))
        entre = [u for u in us if min(u0, u1) + perto < u < max(u0, u1) - perto]
        saida += [(u, v0 + (v1 - v0) * (u - u0) / (u1 - u0)) for u in (entre if u1 > u0 else entre[::-1])]
    return saida


def na_largura(perfil, largura, fora, boca) -> None:
    """`ForaDoTubo` quando a curva corre também na altura do perfil aberto, girado em relação ao tubo ou com o tubo deitado: a alma dele não sairia reta."""
    eixo, fora = np.asarray(boca[1], float), np.asarray(fora, float)
    atravessa = eixo - (eixo @ fora) * fora
    seno = abs(float(atravessa @ np.asarray(largura, float))) / max(float(np.linalg.norm(atravessa)), 1e-9)
    if perfil.forma not in DE_TUBO and (perfil.h * seno) ** 2 / (8.0 * 1000.0 * float(boca[2])) > NA_ALMA:
        raise ForaDoTubo("a alma dele não acompanha o eixo do tubo")


def ate_o_cilindro(pontos, fora, boca) -> np.ndarray:
    """Quanto anda cada ponto, na direção `fora`, até a superfície do cilindro (negativo: já entrou). `ForaDoTubo` quando algum passa ao lado."""
    o, eixo, raio = (np.asarray(boca[0], float), np.asarray(boca[1], float), float(boca[2]))
    w = np.asarray(pontos, float) - o
    fora = np.asarray(fora, float)
    d = fora - (fora @ eixo) * eixo
    w = w - np.outer(w @ eixo, eixo)
    a = float(d @ d)
    if a < 1e-9:
        raise ForaDoTubo("ele corre ao longo do outro")
    b = w @ d
    longe2 = np.maximum((w * w).sum(1) - b * b / a, 0.0)         # o quadrado da distância da geratriz ao eixo do outro
    if float(longe2.max()) > (raio * SEM_FOLGA) ** 2:
        raise ForaDoTubo("um lado dele passa ao lado do tubo")
    return (-b - np.sqrt(np.maximum(a * (raio * raio - longe2), 0.0))) / a


def recuos(perfil, uv, ponta, largura, altura, fora, boca, k: float = 0.001) -> np.ndarray:
    """O que cada ponto (u, v) do contorno, de fora ou do furo, anda da seção que passa em `ponta` até o corte. `k`: da unidade do catálogo, mm, para a das medidas."""
    base = np.array([largura, altura], float)
    if perfil.forma not in DE_TUBO:
        return ate_o_cilindro(np.asarray(ponta, float) + np.asarray(uv, float).reshape(-1, 2) @ base, fora, boca)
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
