"""MET.9t: a torção que a chapa do suporte leva à viga, ao banzo ou ao pilar quando a terça não a segura (D-3777). Sem Qt.

A barra é presa contra o giro em garfos, nas pontas do trecho, livres para empenar ou não, o que for pior,
porque ela pode continuar do outro lado. Cada suporte entra com um momento concentrado; a torção se divide entre a de Saint-Venant e a de empenamento (Vlasov). Na seção aberta, as tensões se somam ao que a barra já usa (NBR 8800, 5.5.2.3); no tubo, 5.5.2.1 e 5.5.2.2.

Medidas em m, forças em kN, tensões em MPa.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

import numpy as np

from estructo.aco import monossimetricas as mono
from estructo.aco.barras import KN, NaoPrevisto
from estructo.aco.materiais import GAMA_A1, Aco, E, G
from estructo.aco.parede_fina import propriedades_linha_media
from estructo.aco.secoes import SecaoAco, linha_media_u

POR_TRECHO = 8                              # pedaços entre dois suportes: a torção pura pode ser maior no meio


@dataclass(frozen=True)
class Esforcos:
    """O maior de cada um ao longo do trecho, por combinação."""
    total: np.ndarray                       # kN·m
    puro: np.ndarray                        # kN·m, de Saint-Venant
    empena: np.ndarray                      # kN·m, de empenamento
    bimomento: np.ndarray                   # kN·m²


@dataclass(frozen=True)
class Verificada:
    aproveitamento: np.ndarray              # por combinação
    torcao: np.ndarray                      # só a parte da torção
    esforcos: Esforcos
    normal: np.ndarray                      # MPa, do bimomento; zero no tubo
    cortante: np.ndarray                    # MPa
    trd: float = 0.0                        # kN·m, do tubo


def esforcos(comprimento: float, onde, momentos, gj: float, eiw: float, solta: str = "") -> Esforcos:
    """`onde`: m do começo do trecho a cada suporte; `momentos`: combinação × suporte (kN·m); `gj` em kN·m² e `eiw` em kN·m⁴ (zero: não empena).
    `solta`: "i" ou "j", a ponta livre para girar; a outra leva tudo. Em cada ponto fixo vale o pior entre empenar livre e não empenar, porque a barra
    pode continuar do outro lado."""
    onde, momentos = np.asarray(onde, float), np.atleast_2d(np.asarray(momentos, float))
    L = comprimento
    if solta == "i":                                                # sempre a partir do ponto fixo
        onde, solta = L - onde, "j"
    k = math.sqrt(gj / eiw) if eiw else 0.0
    total, puro, empena, bi = (np.zeros(len(momentos)) for _ in range(4))
    presos = _nos_fixos(k, onde, momentos, L, bool(solta)) if eiw else [(0.0, 0.0, 0.0)]
    for a, b in itertools.pairwise(sorted({0.0, L, *map(float, onde)})):
        if b - a < 1e-9:
            continue
        antes = onde >= b - 1e-9                                    # o trecho está antes do suporte
        mt = momentos @ _total(antes, onde, L, bool(solta))
        for x in np.linspace(a, b, POR_TRECHO + 1):
            livre = [momentos @ q for q in _empenamento(k, x, onde, antes, L)] if eiw else [np.zeros_like(mt)] * 2
            for no_i, no_j, mais in presos:
                bim, mw = livre
                if eiw:
                    (bi_i, dbi_i), (bi_j, dbi_j) = (_apaga(k, q, L) for q in (x, L - x))
                    bim, mw = bim + no_i * bi_i + no_j * bi_j, mw + no_i * dbi_i - no_j * dbi_j
                m = mt + mais
                total, puro, empena, bi = (np.maximum(q, np.abs(v)) for q, v in ((total, m), (puro, m - mw), (empena, mw), (bi, bim)))
    return Esforcos(total, puro, empena, bi)


def _total(antes, onde, L: float, em_balanco: bool) -> np.ndarray:
    """O momento de torção de um unitário em cada suporte, com as pontas livres para empenar."""
    return np.where(antes, 1.0, 0.0) if em_balanco else np.where(antes, L - onde, -onde) / L


def _empenamento(k: float, x: float, onde, antes, L: float) -> tuple[np.ndarray, np.ndarray]:
    """(bimomento, momento de empenamento) em `x` de um momento unitário em cada suporte, com as pontas livres para empenar: B″ − k²B = 0 entre eles."""
    perto, longe = np.where(antes, x, L - x), np.where(antes, L - onde, onde)
    return _razao(k, longe, perto, L) / k, np.where(antes, 1.0, -1.0) * _razao(k, longe, perto, L, derivada=True)


def _apaga(k: float, x: float, L: float) -> tuple[float, float]:
    """senh(k(L − x))/senh(kL), o bimomento em `x` de um unitário na ponta, e a derivada dele."""
    perto, longe, base = math.exp(-k * x), math.exp(-k * (2 * L - x)), 1 - math.exp(-2 * k * L)
    return (perto - longe) / base, -k * (perto + longe) / base


def _nos_fixos(k: float, onde, momentos, L: float, em_balanco: bool) -> list[tuple]:
    """[(bimomento na ponta 0, na ponta L, o que muda no momento de torção)] por combinação: pontas livres para empenar e cada arranjo das que não empenam.
    Nelas φ′ = 0, isto é, a torção pura se anula; entre dois garfos, o giro é o mesmo nas duas pontas, e o momento de torção muda (B(L) − B(0))/L."""
    def puro(x: float) -> np.ndarray:
        antes = np.full(len(onde), x == 0.0)
        return momentos @ (_total(antes, onde, L, em_balanco) - _empenamento(k, x, onde, antes, L)[1])
    zero, r = np.zeros(len(momentos)), 0.0 if em_balanco else 1 / L
    perto, longe = -_apaga(k, 0.0, L)[1], -_apaga(k, L, L)[1]                         # k·cotgh(kL) e k/senh(kL)
    g0 = puro(0.0)
    saida = [(zero, zero, zero)]
    x0 = -g0 / (perto - r)
    saida.append((x0, zero, -x0 * r))
    if em_balanco:
        return saida
    gl = puro(L)
    xl = gl / (perto - r)
    saida.append((zero, xl, xl * r))
    x0, xl = np.linalg.solve([[perto - r, r - longe], [longe - r, r - perto]], [-g0, -gl])
    saida.append((x0, xl, (xl - x0) * r))
    return saida


def _razao(k: float, longe, perto, L: float, derivada: bool = False) -> np.ndarray:
    """senh(k·longe)·senh(k·perto)/senh(k·L), ou com cosh(k·perto), sem estourar na barra comprida."""
    s = 1.0 if derivada else -1.0
    return np.exp(k * (longe + perto - L)) * (1 - np.exp(-2 * k * longe)) * (1 + s * np.exp(-2 * k * perto)) / (2 * (1 - math.exp(-2 * k * L)))


def setorial(s: SecaoAco) -> tuple[float, float]:
    """(maior área setorial normalizada, m²; maior ∫ω·dA/t, m³) da seção aberta I, U ou Ue, para a tensão normal e o cortante do empenamento."""
    if s.forma == "I" and not s.mesas:
        h0 = s.h - s.tf
        return h0 * s.b / 4, h0 * s.b ** 2 / 16
    if s.forma not in ("U", "Ue"):
        raise NaoPrevisto("a torção do apoio só é verificada em perfil I simétrico, U, Ue e tubo")
    if s.tf != s.tw:                                                                         # laminado, com as mesas mais grossas
        m, h0 = s.b - s.tw / 2, s.h - s.tf
        nos, espessuras = [(m, 0.0), (0.0, 0.0), (0.0, h0), (m, h0)], [s.tf, s.tw, s.tf]
    else:
        nos = linha_media_u(s.h, s.b, s.tw, s.enrijecedor)
        espessuras = [s.tw] * (len(nos) - 1)
    # em pedaços curtos: o máximo da integral cai no meio da parede
    finos, t = [nos[0]], []
    for (p, q), e in zip(itertools.pairwise(nos), espessuras, strict=True):
        n = max(1, math.ceil(math.dist(p, q) / (s.h / 40)))
        finos += [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(1, n + 1)]
        t += [e] * n
    w = propriedades_linha_media(finos, [(i, i + 1, e) for i, e in enumerate(t)]).omega
    soma, maior = 0.0, 0.0
    for i, e in enumerate(t):
        antes, soma = soma, soma + (w[i] + w[i + 1]) / 2 * math.dist(finos[i], finos[i + 1]) * e
        maior = max(maior, abs(antes) / e, abs(soma) / e)
    return max(map(abs, w)), maior


def verificar(s: SecaoAco, aco: Aco, comprimento: float, onde, momentos, usa: float, usa_cortante: float, solta: str = "") -> Verificada:
    """`usa` e `usa_cortante`: o maior aproveitamento da barra no trecho sem a torção, e o do cortante dela."""
    if s.forma in ("TR", "TC"):
        q, trd = esforcos(comprimento, onde, momentos, G * s.j * KN, 0.0, solta), mono.torcao(s, aco, comprimento).rd
        r = q.total / trd
        zero = np.zeros_like(r)
        return Verificada(np.where(r <= 0.20, r, usa + (usa_cortante + r) ** 2), r, q, zero, zero, trd)
    omega, estatico = setorial(s)
    q = esforcos(comprimento, onde, momentos, G * s.j * KN, E * s.cw * KN, solta)
    normal = q.bimomento * omega / s.cw / KN
    cortante = (q.puro * max(s.tf, s.tw) / s.j + q.empena * estatico / s.cw) / KN
    n, v = normal / (aco.fy / GAMA_A1), cortante / (0.6 * aco.fy / GAMA_A1)
    return Verificada(np.maximum(usa + n, usa_cortante + v), np.maximum(n, v), q, normal, cortante)
