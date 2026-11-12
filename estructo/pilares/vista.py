"""Dados das vistas da interação do pilar (U.12a; ADR-0011, D-233): superfície N-Mx-My, curvas 2D e pontos
solicitantes com a 2ª ordem. Sem Qt: a tela (`estructo_ui.pilares`) só desenha o que sai daqui.

Convenção do núcleo (U.2): N > 0 compressão, kN e kN·m; β medido de +My para +Mx, isto é, a direção (My, Mx) =
(cos β, sen β). O momento "na direção β" de um ponto é m = My·cos β + Mx·sen β.

- superfície: a malha (θ, t) dos planos de ruína do U.2 (`elu.superficie_interacao`), fechada nos dois polos (t = 0,
  tração uniforme; t = 3, compressão uniforme εc2);
- curva Mx-My em N constante: a do U.2 (`elu.curva_mx_my`, exata nos pontos);
- curva N-M no plano de β: corte da malha pelo plano que contém o eixo N e a direção β; os vértices ficam sobre
  as arestas da malha (cordas entre pontos da superfície). A superfície do ELU não é convexa em toda parte (na
  passagem do domínio 1 para o 2 há trechos côncavos, achado do U.12a), então o polígono pode passar um pouco para fora entre vértices.
  É só para desenhar: a verificação usa sempre o `aproveitamento_n_constante` (D-224);
- pontos: (N, Mx, My) de 1ª ordem e com a 2ª ordem (Md,tot), com o aproveitamento a N constante (D-224).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class PontoSolicitante:
    nome: str
    n: float
    mx1: float                       # 1ª ordem (M1d, com o mínimo da 11.3.3.4.3 quando for o caso)
    my1: float
    mx: float                        # com a 2ª ordem (Md,tot)
    my: float
    aproveitamento: float            # |M|/|MR| a N constante (D-224); infinito fora dos limites de N

    @property
    def ok(self) -> bool:
        return self.aproveitamento <= 1.0 + 1e-9

    @property
    def tem_segunda_ordem(self) -> bool:
        return math.hypot(self.mx - self.mx1, self.my - self.my1) > 1e-9


@dataclass(frozen=True)
class CenaInteracao:
    malha: np.ndarray                # (n_theta, n_t, 3): N, Mx, My
    n_min: float
    n_max: float
    m_max: float                     # maior |M| da malha (escala do desenho)
    pontos: tuple[PontoSolicitante, ...]


def cena_interacao(secao, solicitacoes, *, n_theta: int = 48, n_t: int = 41) -> CenaInteracao:
    """`solicitacoes` = [(nome, N, Mx1, My1, Mx, My), ...] no sistema do núcleo (ver `contrato.EsforcoPilar`)."""
    from estructo.concreto.secao.elu import aproveitamento_n_constante, limites_normal, superficie_interacao

    malha = superficie_interacao(secao, n_theta, n_t)
    n_min, n_max = limites_normal(secao)
    pts = tuple(PontoSolicitante(nome, n, mx1, my1, mx, my, aproveitamento_n_constante(secao, n, mx, my))
                for nome, n, mx1, my1, mx, my in solicitacoes)
    return CenaInteracao(malha, n_min, n_max, float(np.max(np.hypot(malha[:, :, 1], malha[:, :, 2]))), pts)


def curva_mx_my_fechada(secao, n: float, n_theta: int = 72) -> tuple[np.ndarray, np.ndarray]:
    """(Mx, My) da curva em N = n, com o primeiro ponto repetido no fim; vazios fora dos limites de N."""
    from estructo.concreto.secao.elu import curva_mx_my

    pts = curva_mx_my(secao, n, n_theta)
    if len(pts) < 3:
        return np.array([]), np.array([])
    mx = np.array([p.mx for p in pts] + [pts[0].mx])
    my = np.array([p.my for p in pts] + [pts[0].my])
    return mx, my


def momento_na_direcao(mx, my, beta: float):
    """m = My·cos β + Mx·sen β (componente do momento na direção β)."""
    return np.asarray(my) * math.cos(beta) + np.asarray(mx) * math.sin(beta)


def beta_do_ponto(n_mx: float, n_my: float, mx1: float = 0.0, my1: float = 0.0) -> float:
    """β (rad, de +My para +Mx) do plano N-M de um ponto: a direção do momento total; sem ele, a da 1ª ordem; sem
    momento nenhum, π/2 (plano N-Mx)."""
    if math.hypot(n_mx, n_my) > 0.0:
        return math.atan2(n_mx, n_my)
    if math.hypot(mx1, my1) > 0.0:
        return math.atan2(mx1, my1)
    return math.pi / 2


def corte_n_m(malha: np.ndarray, beta: float) -> tuple[np.ndarray, np.ndarray]:
    """(m, N) do corte da superfície pelo plano que contém o eixo N e a direção β (m > 0 do lado de β, m < 0 do
    lado de β + π), como polígono fechado. Interseção da malha quadrilateral com o plano, nas arestas em θ e em t;
    os pontos são ordenados pelo ângulo em torno do centro, nas coordenadas normalizadas (a curva é estrelada em
    relação ao centro, mesmo com os trechos côncavos)."""
    n, mx, my = malha[:, :, 0], malha[:, :, 1], malha[:, :, 2]
    d = mx * math.cos(beta) - my * math.sin(beta)        # distância ao plano (componente normal a β)
    m = momento_na_direcao(mx, my, beta)
    nt = malha.shape[1]
    pts = []

    def aresta(i0, j0, i1, j1):
        a, b = d[i0, j0], d[i1, j1]
        if a == 0.0:
            pts.append((m[i0, j0], n[i0, j0]))
        if a * b < 0.0:
            s = a / (a - b)
            pts.append((m[i0, j0] + s * (m[i1, j1] - m[i0, j0]), n[i0, j0] + s * (n[i1, j1] - n[i0, j0])))

    for i in range(malha.shape[0]):
        i1 = (i + 1) % malha.shape[0]
        for j in range(nt):
            aresta(i, j, i1, j)                         # ao longo de θ (fechado)
            if j + 1 < nt:
                aresta(i, j, i, j + 1)                  # ao longo de t
    # os dois polos (N mínimo e N máximo) estão no corte por definição
    for j in (0, nt - 1):
        pts.append((float(np.mean(m[:, j])), float(np.mean(n[:, j]))))
    p = np.array(pts)
    esc = np.maximum(np.max(np.abs(p), axis=0), 1e-12)
    q = p / esc
    c = q.mean(axis=0)
    ordem = np.argsort(np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0]))
    p = p[ordem]
    # remove repetidos (o mesmo nó achado por duas arestas)
    sel = [0] + [k for k in range(1, len(p)) if np.max(np.abs((p[k] - p[k - 1]) / esc)) > 1e-9]
    p = p[sel]
    p = np.vstack([p, p[:1]])
    return p[:, 0], p[:, 1]
