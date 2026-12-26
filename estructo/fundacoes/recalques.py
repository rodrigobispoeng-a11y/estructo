"""Recalque dos pilares na fundação e distorção angular entre vizinhos: o que a bacia de recalques do edifício (`interacao.bacia`) usa. Sem Qt; kN, m
(recalques em m). A conta própria de 28/11/2026 (D-725) saiu na SE.10d: o visualizador de esforços mostra a mesma bacia da interação solo-estrutura.

Distorção angular β = |wi − wj| / dij entre pilares vizinhos (arestas da triangulação de Delaunay das bases) e entre os pilares do mesmo bloco ou
sapata, contra 1/500 (Skempton & MacDonald, 1956, e Bjerrum, 1963, limite de segurança para fissuras em paredes; o mesmo de
`blocos.campo.LIMITE_DISTORCAO` e o padrão do SapataCalc, `distortion_limit`). Viga alavanca: divisa com N + ΔN (Bastos, 2019, 1.10), equilíbrio com
N − ΔN/2 (NBR 6122:2022, 5.7).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao

LIMITE_DISTORCAO = 1 / 500        # Skempton & MacDonald (1956); Bjerrum (1963)
TOL = 1e-9


@dataclass(frozen=True)
class RecalquePilar:
    pilar_id: str
    nome: str
    x: float                      # m, planta
    y: float
    z: float                      # m, cota do fundo da fundação
    w: float                      # m, para baixo positivo
    elemento_id: str              # sapata ou bloco
    elemento: str                 # nome
    tipo: str                     # "sapata" | "bloco"


@dataclass(frozen=True)
class Distorcao:
    a: str                        # ids dos pilares
    b: str
    distancia: float              # m
    dw: float                     # m, |wa − wb|
    mesmo_elemento: bool
    limite: float = LIMITE_DISTORCAO   # β admissível (critério `fundacoes_distorcao_limite`, 1/n)

    @property
    def beta(self) -> float:
        return self.dw / self.distancia if self.distancia > TOL else 0.0

    @property
    def um_sobre(self) -> float | None:
        """n de β = 1/n (None: sem diferença de recalque)."""
        return None if self.beta <= TOL else 1.0 / self.beta

    @property
    def ok(self) -> bool:
        return self.beta <= self.limite + TOL


# ------------------------------------------------------------------------------------------------- funções puras


def plano_rigido(pontos: list[tuple[float, float, float]]) -> tuple[float, float, float]:
    """(a, b, c) de w = a + b·x + c·y que melhor ajusta os recalques (x, y, w) das estacas (mínimos quadrados; o bloco
    rígido gira e translada). Estacas alinhadas: a solução de menor norma (sem giro em torno da linha)."""
    if not pontos:
        raise ValueError("sem estacas")
    p = np.asarray(pontos, dtype=float)
    cx, cy = p[:, 0].mean(), p[:, 1].mean()
    A = np.column_stack([np.ones(len(p)), p[:, 0] - cx, p[:, 1] - cy])
    (a, b, c), *_ = np.linalg.lstsq(A, p[:, 2], rcond=None)
    return float(a - b * cx - c * cy), float(b), float(c)


def triangulacao(pontos: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Delaunay (scipy); menos de 3 pontos ou todos alinhados: nenhum triângulo."""
    if len(pontos) < 3:
        return []
    from scipy.spatial import Delaunay, QhullError
    try:
        return [tuple(int(i) for i in s) for s in Delaunay(np.asarray(pontos, dtype=float)).simplices]
    except QhullError:
        return []


def pares_vizinhos(pontos: list[tuple[float, float]]) -> set[tuple[int, int]]:
    """Arestas da triangulação de Delaunay; sem triângulos (até 2 pontos ou alinhados), os vizinhos em sequência ao
    longo da linha."""
    tri = triangulacao(pontos)
    if tri:
        return {tuple(sorted((t[i], t[(i + 1) % 3]))) for t in tri for i in range(3)}
    if len(pontos) < 2:
        return set()
    p = np.asarray(pontos, dtype=float)
    d = p[-1] - p[0] if np.linalg.norm(p[-1] - p[0]) > TOL else np.array([1.0, 0.0])
    ordem = list(np.argsort(p @ d))
    return {tuple(sorted((int(i), int(j)))) for i, j in zip(ordem, ordem[1:])}


def distorcoes(pilares: list[RecalquePilar], limite: float = LIMITE_DISTORCAO) -> list[Distorcao]:
    """β entre vizinhos (Delaunay) e entre os pilares do mesmo elemento de fundação, sem repetir pares."""
    pares = pares_vizinhos([(p.x, p.y) for p in pilares])
    for i, a in enumerate(pilares):
        for j in range(i + 1, len(pilares)):
            if pilares[j].elemento_id == a.elemento_id:
                pares.add((i, j))
    saida = []
    for i, j in sorted(pares):
        a, b = pilares[i], pilares[j]
        saida.append(Distorcao(a.pilar_id, b.pilar_id, math.dist((a.x, a.y), (b.x, b.y)), abs(a.w - b.w),
                               a.elemento_id == b.elemento_id, limite))
    return saida


def sondagem_mais_proxima(edificio, x: float, y: float, elemento=None):
    """(sondagem, cota da boca) mais próxima em planta, ou a escolhida no `elemento` (SE.7b); (None, None) sem sondagem."""
    from estructo.fundacoes.interacao.perfis import ESCOLHIDA, da_fundacao
    from estructo.modelo.sondagens import cota_da_boca
    escolhido = da_fundacao(elemento, "")
    melhor = None
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sondagens", []) or []:
            if escolhido[0] == ESCOLHIDA and s.id != escolhido[1]:
                continue
            d = math.dist((x, y), (s.x, s.y))
            if melhor is None or d < melhor[0]:
                melhor = (d, s, cota_da_boca(s, pav.cota))
    return (None, None) if melhor is None else (melhor[1], melhor[2])


# ------------------------------------------------------------------------------------------------- do modelo


def _centro_pilar(edificio, pilar, pav_id):
    from estructo.geometria.poligonos import centroide
    from estructo.modelo import sapatas as sm
    try:
        return centroide(sm.secao_do_pilar(edificio, pilar, pav_id))
    except (ValueError, KeyError, ZeroDivisionError):
        return float(pilar.x), float(pilar.y)


def reacao_alavanca(N1: float, ell: float, e: float) -> float:
    """ΔN = R1 − N1 da viga alavanca, R1 = N1·ℓ/(ℓ − e) (Bastos, 2019, 1.10; equilíbrio de momentos no apoio do P2):
    ℓ entre os eixos dos pilares, e do eixo do P1 ao centro da sapata de divisa."""
    if ell - e <= TOL:
        raise ValueError("viga alavanca: excentricidade maior que o vão")
    return N1 * ell / (ell - e) - N1


def _alavancas(edificio, pav, acoes, avisos: list[str]) -> dict[str, float]:
    """{id da sapata: ΔN em kN}: + ΔN na de divisa, − ΔN/2 na sapata do equilíbrio (NBR 6122:2022, 5.7: só metade do
    alívio), com o N do P1 na quase permanente."""
    from estructo.fundacoes.sapatas import cargas as sc
    sapatas = {s.id: s for s in getattr(pav, "sapatas", []) or []}
    pilares = {p.id: p for p in pilares_da_fundacao(edificio)}
    saida_ = {}
    for va in getattr(pav, "vigas_alavanca", []) or []:
        s1 = sapatas.get(va.sapata_divisa)
        s2 = sapatas.get(va.equilibrio)
        p2_id = s2.pilares[0] if s2 is not None and s2.pilares else va.equilibrio
        if s1 is None or not s1.pilares or s1.pilares[0] not in acoes or p2_id not in pilares:
            avisos.append(f"{va.nome}: alavanca sem o pilar da divisa ou do equilíbrio; sem o ΔN")
            continue
        p1 = _centro_pilar(edificio, pilares[s1.pilares[0]], pav.id)
        p2 = _centro_pilar(edificio, pilares[p2_id], pav.id)
        uc, vc, _B, _L = sc._centro_da_base(s1)
        c1 = (s1.origem[0] + uc * math.cos(s1.angulo) - vc * math.sin(s1.angulo),
              s1.origem[1] + uc * math.sin(s1.angulo) + vc * math.cos(s1.angulo))
        ell = math.dist(p1, p2)
        if ell <= TOL:
            continue
        u = ((p2[0] - p1[0]) / ell, (p2[1] - p1[1]) / ell)
        e = max(0.0, (c1[0] - p1[0]) * u[0] + (c1[1] - p1[1]) * u[1])
        try:
            dn = reacao_alavanca(float(acoes[s1.pilares[0]].N), ell, e)
        except ValueError as erro:
            avisos.append(f"{va.nome}: {erro}")
            continue
        saida_[s1.id] = saida_.get(s1.id, 0.0) + dn
        if s2 is not None:
            saida_[s2.id] = saida_.get(s2.id, 0.0) - dn / 2
    return saida_
