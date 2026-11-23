"""Arranjo das barras longitudinais na seção: barras por camada, espaçamentos livres mínimos
(NBR 6118:2023 com a Emenda 1 de 2026, 18.3.2.2), posição de cada barra e o centroide da armadura; armadura de pele
(17.3.5.2.3). Motor do `detalhamento.py` do VigaCalc copiado sem mudar o cálculo (D-281, V.13). Sem Qt.

Coordenadas em cm: x a partir da face esquerda da alma, profundidade a partir da face da seção em
que a armadura está (tracionada ou comprimida). Bitolas e agregado em mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.vigas import parametros as pm


class ErroDetalhamento(ValueError):
    """Arranjo impossível; a mensagem vai direto para a tela."""


@dataclass(frozen=True)
class Barra:
    x: float                 # cm, a partir da face esquerda da alma
    prof: float              # cm, do centro da barra à face da seção
    phi: float               # mm


@dataclass(frozen=True)
class Arranjo:
    n: int
    phi: float               # mm
    por_camada: list[int]
    barras: list[Barra]
    ah_min: float            # cm
    av_min: float            # cm
    ah: float                # cm, espaçamento livre real na camada mais cheia
    c: float                 # cm, cobrimento nominal
    phi_t: float             # mm, estribo

    @property
    def area(self) -> float:
        return self.n * pm.area_barra(self.phi)

    @property
    def camadas(self) -> int:
        return len(self.por_camada)

    @property
    def prof_cg(self) -> float:
        """Distância do centroide das barras à face (acg ou d′), em cm."""
        return sum(b.prof for b in self.barras) / self.n if self.n else 0.0

    def texto(self) -> str:
        phi = f"{self.phi:g}".replace(".", ",")
        return f"{self.n} Ø{phi}"


def espacamentos(phi: float, d_agregado: float) -> tuple[float, float]:
    """(ah,min, av,min) em cm pelo 18.3.2.2: maior entre 20 mm, a bitola e 1,2 (horizontal) ou
    0,5 (vertical) vez a dimensão máxima do agregado."""
    ah = max(2.0, phi / 10.0, 1.2 * d_agregado / 10.0)
    av = max(2.0, phi / 10.0, 0.5 * d_agregado / 10.0)
    return ah, av


def arranjar(n: int, phi: float, bw: float, c: float, phi_t: float,
             d_agregado: float, vibrador: float = 0.0) -> Arranjo:
    """Distribui n barras de bitola phi em camadas, o máximo possível na primeira, encostadas
    nos ramos do estribo (as das pontas) e igualmente espaçadas.

    vibrador (cm, D-522): abertura livre para a agulha do vibrador em cada camada (18.3.2.2 pede que o arranjo
    permita a vibração; o valor é critério do projeto). Com vibrador > 0, uma camada de k barras cabe se
    k·φ + (k − 2)·ah,min + vibrador ≤ largura interna; se o espaçamento igual já deixa a abertura, nada muda;
    senão as barras se juntam em dois grupos (o da esquerda com a barra a mais) e a abertura fica no meio.
    Duas barras, uma em cada canto, sempre cabem (abertura que der)."""
    if n < 0:
        raise ErroDetalhamento("O número de barras não pode ser negativo.")
    ah_min, av_min = espacamentos(phi, d_agregado)
    if n == 0:
        return Arranjo(0, phi, [], [], ah_min, av_min, math.inf, c, phi_t)
    if n == 1:
        raise ErroDetalhamento("Use pelo menos 2 barras, uma em cada canto do estribo.")
    d = phi / 10.0
    livre = bw - 2.0 * (c + phi_t / 10.0)             # largura interna do estribo
    cabem = int(math.floor((livre + ah_min) / (d + ah_min) + 1e-9))
    if cabem < 2:
        raise ErroDetalhamento((f"Não cabem 2 barras Ø{phi:g} na largura bw = {bw:g} cm com "
                                f"cobrimento {c:g} cm e estribo Ø{phi_t:g}").replace(".", ",")
                               + ".")
    if vibrador > 0:
        # k·d + (k − 2)·ah,min + vibrador ≤ livre  →  k ≤ (livre − vibrador + 2·ah,min)/(d + ah,min)
        k_vib = int(math.floor((livre - vibrador + 2.0 * ah_min) / (d + ah_min) + 1e-9))
        cabem = min(cabem, max(2, k_vib))
    por_camada: list[int] = []
    resto = n
    while resto:
        k = min(cabem, resto)
        if resto - k == 1 and k > 2:                  # nenhuma camada com uma barra só
            k -= 1
        por_camada.append(k)
        resto -= k
    barras: list[Barra] = []
    x0 = c + phi_t / 10.0 + d / 2.0
    for i, k in enumerate(por_camada):
        prof = c + phi_t / 10.0 + d / 2.0 + i * (d + av_min)
        barras += [Barra(x0 + x, prof, phi) for x in _posicoes(k, d, livre, vibrador)]
    k_max = por_camada[0]
    ah = _menor_folga(k_max, d, livre, vibrador)
    return Arranjo(n, phi, por_camada, barras, ah_min, av_min, ah, c, phi_t)


def _com_abertura(k: int, d: float, livre: float, vibrador: float) -> bool:
    """A camada de k barras precisa juntar as barras para abrir o vibrador (D-522)?"""
    return vibrador > 0 and k > 2 and (livre - k * d) / (k - 1) < vibrador - 1e-9


def _posicoes(k: int, d: float, livre: float, vibrador: float) -> list[float]:
    """Eixos das k barras a partir do eixo da 1ª (cm)."""
    if k == 1:
        return [0.0]
    if not _com_abertura(k, d, livre, vibrador):
        passo = (livre - d) / (k - 1)
        return [j * passo for j in range(k)]
    folga = (livre - k * d - vibrador) / (k - 2)        # as demais folgas, iguais
    esq = (k + 1) // 2
    xs, x = [], 0.0
    for j in range(k):
        xs.append(x)
        x += d + (vibrador if j == esq - 1 else folga)
    return xs


def _menor_folga(k: int, d: float, livre: float, vibrador: float) -> float:
    if not _com_abertura(k, d, livre, vibrador):
        return (livre - k * d) / (k - 1)
    return min(vibrador, (livre - k * d - vibrador) / (k - 2))


def barras_para_area(area: float, phi: float) -> int:
    """Menor número de barras (pelo menos 2) com área ≥ area."""
    return max(2, math.ceil(area / pm.area_barra(phi) - 1e-9))


def armadura_pele(bw: float, h: float) -> float | None:
    """Área por face (cm²) da armadura de pele (17.3.5.2.3): 0,10 % de Ac,alma = bw·h por face,
    no máximo 5 cm²/m de altura; dispensada com h ≤ 60 cm (None)."""
    if h <= 60.0:
        return None
    return min(0.001 * bw * h, 5.0 * h / 100.0)


@dataclass(frozen=True)
class Pele:
    """Barras da armadura de pele, iguais nas duas faces laterais da alma."""

    area_face: float         # cm² exigidos por face
    phi: float               # mm
    n_face: int
    s: float                 # cm, espaçamento vertical entre eixos (≤ 20 cm)
    barras: list[Barra]      # das duas faces; prof medida a partir da face SUPERIOR

    @property
    def area_adotada(self) -> float:
        return self.n_face * pm.area_barra(self.phi)

    def texto(self) -> str:
        phi = f"{self.phi:g}".replace(".", ",")
        return f"{self.n_face} Ø{phi} por face"


S_PELE_MAX = 20.0            # cm (17.3.5.2.3)


def armar_pele(area_face: float, phi: float, bw: float, c: float, phi_t: float,
               y_sup: float, y_inf: float) -> Pele:
    """Distribui a armadura de pele entre as barras longitudinais extremas: y_sup e y_inf são as
    profundidades (a partir da face superior) das camadas mais próximas da meia altura. O número
    de barras por face atende à área e ao espaçamento máximo de 20 cm."""
    vao = y_inf - y_sup
    if vao <= 0:
        raise ErroDetalhamento("Não há altura livre para a armadura de pele.")
    a1 = pm.area_barra(phi)
    n = max(math.ceil(area_face / a1 - 1e-9), math.ceil(vao / S_PELE_MAX - 1e-9) - 1, 1)
    s = vao / (n + 1)
    x = c + phi_t / 10.0 + phi / 20.0
    barras = [Barra(xb, y_sup + (i + 1) * s, phi) for i in range(n) for xb in (x, bw - x)]
    return Pele(area_face=area_face, phi=phi, n_face=n, s=s, barras=barras)
