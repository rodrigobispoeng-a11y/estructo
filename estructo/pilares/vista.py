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


# --- U.12b: seção com o plano de deformação e as tensões ----------------------------------------------------------
@dataclass(frozen=True)
class BarraNaSecao:
    x: float
    y: float
    bitola_mm: float
    eps: float                       # deformação (compressão +)
    sigma: float                     # kPa, tensão no aço (compressão +)


@dataclass(frozen=True)
class CenaSecao:
    contornos: tuple                 # anéis externos e furos (arrays n×2)
    plano: object                    # PlanoDeformacao
    linha_neutra: tuple              # segmentos ((x0, y0), (x1, y1)) dentro da seção com ε = 0
    xs: np.ndarray                   # grade do concreto
    ys: np.ndarray
    sigma_c: np.ndarray              # kPa, (len(ys), len(xs)); NaN fora do concreto
    barras: tuple[BarraNaSecao, ...]
    eps_c_max: float                 # maior encurtamento no concreto (vértices)
    eps_s_min: float                 # maior alongamento nas barras (negativo)
    sigma_c_max: float               # kPa, tensão do concreto na fibra de εc,máx (exata, não a da grade)
    linha_eps_c2: tuple = ()         # trechos com ε = εc2 (início do patamar do diagrama parábola-retângulo)


def _linha_neutra(secao, plano) -> tuple:
    """Trechos da reta ε = 0 dentro da seção: interseções com as arestas de todos os anéis, ordenadas ao longo da
    reta; fica cada par consecutivo cujo ponto médio está no concreto (robusto quando a reta só toca um vértice)."""
    aneis = secao._aneis()
    a, b, c = plano.phi_y, plano.phi_x, plano.e0          # a·x + b·y + c = 0
    if math.hypot(a, b) < 1e-15:
        return ()
    d = np.array([-b, a]) / math.hypot(a, b)               # direção da reta
    pts = []
    for anel in aneis:
        for p, q in zip(anel, np.roll(anel, -1, axis=0)):
            fp, fq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
            if fp == 0.0:
                pts.append(tuple(p))
            elif fp * fq < 0.0:
                s = fp / (fp - fq)
                pts.append(tuple(p + s * (q - p)))
    pts = sorted(set((round(x, 12), round(y, 12)) for x, y in pts), key=lambda t: t[0] * d[0] + t[1] * d[1])
    return tuple((pts[k], pts[k + 1]) for k in range(len(pts) - 1)
                 if bool(secao.contem((pts[k][0] + pts[k + 1][0]) / 2, (pts[k][1] + pts[k + 1][1]) / 2)))


def cena_secao(secao, plano, n_grade: int = 120) -> CenaSecao:
    """Tensões do concreto numa grade e nas barras para o `plano` dado, com o diagrama do concreto da própria
    `secao` (para o plano de `plano_elu`, passar a seção no diagrama do ELU: `secao_elu`)."""
    ext = secao.extremos()
    (x0, y0), (x1, y1) = ext.min(axis=0), ext.max(axis=0)
    passo = max(x1 - x0, y1 - y0) / n_grade
    xs = np.arange(x0 + passo / 2, x1, passo)
    ys = np.arange(y0 + passo / 2, y1, passo)
    gx, gy = np.meshgrid(xs, ys)
    sig = np.where(secao.contem(gx, gy), secao.concreto.tensao(plano.em(gx, gy)), np.nan)
    barras = tuple(BarraNaSecao(b.x, b.y, b.bitola_mm, float(plano.em(b.x, b.y)),
                                float(b.aco.tensao(plano.em(b.x, b.y)))) for b in secao.barras)
    from dataclasses import replace

    eps_v = plano.em(ext[:, 0], ext[:, 1])
    patamar = _linha_neutra(secao, replace(plano, e0=plano.e0 - secao.concreto.eps_c2))
    return CenaSecao(tuple(secao._aneis()), plano, _linha_neutra(secao, plano), xs, ys, sig, barras,
                     float(np.max(eps_v)), min((b.eps for b in barras), default=0.0),
                     float(secao.concreto.tensao(float(np.max(eps_v)))), patamar)


def secao_elu(secao):
    """A seção com o concreto no diagrama do ELU (17.2.2), sem fluência."""
    from dataclasses import replace

    from estructo.concreto.secao.materiais import DIAGRAMA_ELU
    return replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_ELU, fluencia=0.0))


def plano_elu(secao, n: float, mx: float, my: float):
    """Plano de deformação de equilíbrio no ELU (diagrama 17.2.2) para (N, Mx, My) do núcleo; None se não há
    equilíbrio dentro dos limites de deformação (ponto fora da superfície)."""
    from estructo.concreto.secao.equilibrio import equilibrio
    from estructo.concreto.secao.momento_curvatura import _excesso

    elu = secao_elu(secao)
    r = equilibrio(elu, n, mx, my)
    if not r.convergiu or _excesso(elu, r.plano) > 1e-9:
        return None
    return r.plano


@dataclass(frozen=True)
class DeformadaLance:
    """Resultado do método geral num lance para o desenho: deformada e momentos ao longo da altura (U.12b)."""
    nome: str                        # combinação
    direcao: str                     # "Mx" ou "My" (momento do núcleo analisado)
    resultado: object                # metodo_geral.ResultadoBarra
    m1_base: float                   # kN·m, 1ª ordem nas extremidades (sem a imperfeição)
    m1_topo: float

    def m1(self) -> np.ndarray:
        x = np.asarray(self.resultado.x)
        return self.m1_base + (self.m1_topo - self.m1_base) * x / x[-1]
