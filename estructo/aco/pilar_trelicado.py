"""Pilar treliçado como barra composta (MET.20f, D-3144). Sem Qt; m, kN, MPa.

A NBR 8800:2024 (5.3.6.4) manda tirar a força de flambagem da barra composta de análise de estabilidade elástica ou de procedimento aceito.
Aqui é o da EN 1993-1-1:2005, 6.4: barra com a inércia dos banzos afastados e a flexibilidade da alma ao cortante, curvatura inicial de
L/500 e a 2ª ordem dela. O que passa do pórtico volta para cada banzo, diagonal e travessa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.aco import barras as ba
from estructo.aco.materiais import E

CURVATURA = 1 / 500                          # EN 1993-1-1, 6.4.1(1)
KN = 1000.0
JUNTO = 0.35                                 # m: travamentos dos banzos a até isto são um só


def rigidez_com_diagonais(ad: float, a: float, h0: float, planos: int = 1, av: float = 0.0) -> float:
    """Sv (kN) da alma com uma diagonal em cada altura `a` (EN 1993-1-1, Tabela 6.8). `av`: área do montante quando ele leva o cortante
    (diagonais todas para o mesmo lado); no zigue-zague a força passa de uma diagonal à outra e ele fica de fora."""
    d = math.hypot(a, h0)
    sv = planos * E * KN * ad * a * h0 ** 2 / d ** 3
    return sv / (1 + ad * h0 ** 3 / (av * d ** 3)) if av else sv


def rigidez_com_travessas(ich: float, ib: float, a: float, h0: float, planos: int = 1) -> float:
    """Sv (kN) da alma só com travessas engastadas (EN 1993-1-1, 6.4.3.1(2)). `ich`: inércia dos banzos de um lado no plano da alma."""
    return min(24 * E * KN * ich / (a ** 2 * (1 + 2 * ich * h0 / (planos * ib * a))), 2 * math.pi ** 2 * E * KN * ich / a ** 2)


def inercia_efetiva(ach: float, h0: float, ich: float = 0.0, comprimento: float = 0.0) -> float:
    """Ief (m⁴) de dois lados com área `ach`. `ich` só entra na alma de travessas (6.4.3.1(3), Tabela 6.10)."""
    vigas = 0.5 * h0 ** 2 * ach
    if not ich:
        return vigas
    i1 = vigas + 2 * ich
    lam = comprimento / math.sqrt(i1 / (2 * ach))
    return vigas + 2 * min(1.0, max(0.0, 2 - lam / 75)) * ich


@dataclass(frozen=True)
class Trecho:
    """O pilar entre dois travamentos no plano do eixo `eixo`."""
    eixo: int
    x0: float
    x1: float
    kl: float                                 # m
    ne: float                                 # kN, sem a flexibilidade da alma
    sv: float                                 # kN

    @property
    def ncr(self) -> float:
        """Força crítica com a flexibilidade ao cortante (Timoshenko e Gere, Theory of Elastic Stability, 2.17)."""
        return 1 / (1 / self.ne + 1 / self.sv)

    def segunda_ordem(self, n, m1):
        """(momento da curvatura inicial, acréscimo do momento do pórtico), com a força `n` abaixo de `ncr`."""
        sobe = 1 / (1 - n / self.ncr)
        return n * self.kl * CURVATURA * sobe, m1 * (sobe - 1)

    def cortante(self, acrescimo):
        """O cortante do acréscimo de momento em meia onda de seno (6.4.1(7))."""
        return math.pi * acrescimo / self.kl


def no_plano(barra, direcao, s) -> tuple[float, int, int]:
    """(inércia da seção na flexão que desloca a barra em `direcao`, posições do cortante e do momento nos seis esforços locais)."""
    from estructo.modelo.barras_metalicas import eixos_locais
    altura = eixos_locais(barra.inicio, barra.fim, barra.angulo)[2]
    return (s.ix, 2, 4) if abs(float(np.dot(altura, direcao))) > 0.7 else (s.iy, 1, 5)


class Conjunto:
    """Um `conjuntos_metalicos.PilarTrelicado` com as seções dele e os trechos entre travamentos."""

    def __init__(self, pilar, secao_de, presos: list[list[float]], topo_livre: list[bool], k_balanco: float):
        """`presos`: por eixo, as abscissas dos travamentos, com 0 e, se o topo é seguro, o comprimento."""
        self.p, self.secao_de = pilar, secao_de
        self.lados = len(pilar.banzos) // 2                                  # banzos em cada lado, e planos de alma, de cada eixo
        self.trechos: list[Trecho] = []
        for eixo, (h0, w) in enumerate(zip(pilar.h, pilar.eixos)):
            ach = self.lados * min(secao_de(b).area for b in pilar.banzos)
            ich = self.lados * min(no_plano(b, w, secao_de(b))[0] for b in pilar.banzos) if pilar.so_travessas else 0.0
            sv = self._sv(eixo, h0, ich)
            pontos = [*presos[eixo], *([pilar.comprimento] if topo_livre[eixo] else [])]
            for x0, x1 in zip(pontos, pontos[1:]):
                kl = (x1 - x0) * (k_balanco if topo_livre[eixo] and x1 == pontos[-1] else 1.0)
                self.trechos.append(Trecho(eixo, x0, x1, kl, math.pi ** 2 * E * KN * inercia_efetiva(ach, h0, ich, kl) / kl ** 2, sv))

    def _sv(self, eixo: int, h0: float, ich: float) -> float:
        papel = "Montante" if self.p.so_travessas else "Diagonal"
        da_alma = [b for b, e, q in self.p.alma if e == eixo and q == papel]
        if not da_alma:
            raise ba.NaoPrevisto("alma sem diagonal nem travessa")
        if self.p.so_travessas:
            return rigidez_com_travessas(ich, min(no_plano(b, self.p.t, self.secao_de(b))[0] for b in da_alma), self.p.painel, h0, self.lados)
        if self.p.niveis:                                     # MET.44c: painéis desiguais; vale a diagonal menos rígida
            travessas = [self.secao_de(b).area for b, e, q in self.p.alma if e == eixo and q == "Montante"]
            av = min(travessas) if self.p.travessas_levam else 0.0
            return min(rigidez_com_diagonais(self.secao_de(b).area, abs(float(np.dot(np.subtract(b.fim, b.inicio), self.p.t))), h0, self.lados, av) for b in da_alma)
        return rigidez_com_diagonais(min(self.secao_de(b).area for b in da_alma), self.p.painel, h0, self.lados)

    def forcas(self, normais: np.ndarray, da_alma=0.0) -> tuple[np.ndarray, list[np.ndarray]]:
        """(compressão, [momento em cada eixo]) por combinação e painel. `normais`: banzo × combinação × painel, compressão positiva; `da_alma`:
        a parte vertical das diagonais, que se encurtam com os banzos."""
        sinais = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)][:len(self.p.banzos)], dtype=float)
        return normais.sum(axis=0) + da_alma, [np.tensordot(sinais[:, e] * h0 / 2, normais, axes=(0, 0)) for e, h0 in enumerate(self.p.h)]

    def acrescimos(self, normais: np.ndarray, centros: np.ndarray, da_alma=0.0):
        """[(trecho, N, M do pórtico, momento da curvatura inicial, acréscimo do M do pórtico, passa de Ncr)] por combinação."""
        return self.por_trecho(*self.forcas(normais, da_alma), centros)

    def por_trecho(self, n: np.ndarray, ms: list[np.ndarray], centros: np.ndarray):
        """`acrescimos` a partir da compressão e dos momentos de `forcas`."""
        saida = []
        for t in self.trechos:
            dentro = (centros > t.x0) & (centros < t.x1)
            if not dentro.any():
                continue
            nt, m1 = np.maximum(n[:, dentro].max(axis=1), 0.0), np.abs(ms[t.eixo][:, dentro]).max(axis=1)
            fora = nt >= 0.999 * t.ncr
            curva, mais = t.segunda_ordem(np.where(fora, 0.0, nt), m1)
            saida.append((t, nt, m1, curva, mais, fora))
        return saida
