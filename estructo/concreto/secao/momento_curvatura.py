"""Relação momento-curvatura N-M-1/r em qualquer direção e rigidez secante (U.4, ADR-0011, proposta 3.3).

Para uma força normal N e uma direção β do vetor momento (rad, de +My para +Mx, como em `elu`), cada curvatura
k ≥ 0 tem um plano ε = ε0 + k·(x·cos α + y·sin α) em que N resulta igual ao dado e o momento resultante fica
na direção β; α (direção do vetor curvatura) só coincide com β em seção simétrica. A curva termina na curvatura
última: borda de concreto em εcu, barra mais tracionada em −10‰ ou, com a seção toda comprimida, εc2 no ponto
do pivô C (17.2.2). Momentos em relação à origem das coordenadas da seção, que deve ser o centroide (eixo do
pilar): fora dele, M(1/r = 0) = N·e e a rigidez secante perde o sentido.

Rigidez secante (NBR 6118:2023, 15.3.1, Figura 15.1): curva com o diagrama de 2ª ordem e N = NRd/γf3; o
ponto B tem M = MRd/γf3, com MRd o momento resistente de cálculo em N = NRd (diagrama de ELU, `elu`);
(EI)sec = (MRd/γf3)/(1/r)B e κsec = (EI)sec/(Ac·h²·fcd), h a altura da seção na direção da flexão.
O diagrama de 2ª ordem segue a hipótese da D-223 (`Concreto(diagrama="segunda_ordem")`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
from scipy.optimize import brentq

from estructo.concreto.secao.elu import EPS_SU, momento_resistente
from estructo.concreto.secao.geometria import SecaoConcreto
from estructo.concreto.secao.integracao import PlanoDeformacao, esforcos
from estructo.concreto.secao.materiais import DIAGRAMA_ELU, DIAGRAMA_SEGUNDA_ORDEM

GAMA_F3 = 1.1           # 15.3.1


@dataclass(frozen=True)
class PontoMC:
    curvatura: float    # 1/m, módulo do vetor curvatura
    momento: float      # kN·m, componente do momento na direção β
    plano: PlanoDeformacao
    alfa: float         # direção do vetor curvatura (rad)


class SemEquilibrio(ValueError):
    """N fora da capacidade da seção ou curvatura além da última."""


def _plano(e0: float, k: float, alfa: float) -> PlanoDeformacao:
    return PlanoDeformacao(e0, phi_x=k * math.sin(alfa), phi_y=k * math.cos(alfa))


def ponto_com_curvatura(secao: SecaoConcreto, n: float, beta: float, k: float,
                        inicial: tuple[float, float] | None = None, tol: float = 1e-11) -> PontoMC:
    """Plano com curvatura k, N = n e momento na direção β: Newton em (ε0, α) com a tangente do núcleo."""
    cb, sb = math.cos(beta), math.sin(beta)
    e0, alfa = inicial if inicial is not None else (0.0, beta)
    if k == 0.0:                                   # sem curvatura: só o equilíbrio de N (α indefinido, fica β)
        def fn(e):
            return esforcos(secao, PlanoDeformacao(e)).n - n
        try:
            e0 = brentq(fn, -EPS_SU, secao.concreto.eps_c2, xtol=1e-16)
        except ValueError as erro:
            raise SemEquilibrio("N fora da capacidade da seção") from erro
        r = esforcos(secao, PlanoDeformacao(e0))
        return PontoMC(0.0, r.mx * sb + r.my * cb, PlanoDeformacao(e0), beta)
    a = secao.momentos_de_area()[0]
    escala_n = secao.concreto.sigma_pico * a
    escala_m = escala_n * math.sqrt(a)
    for _ in range(80):
        p = _plano(e0, k, alfa)
        r = esforcos(secao, p)
        # resíduos: N − n e a componente do momento perpendicular a β: Mx·cosβ − My·sinβ
        f = np.array([(r.n - n) / escala_n, (r.mx * cb - r.my * sb) / escala_m])
        if np.linalg.norm(f) < tol:
            m = r.mx * sb + r.my * cb
            return PontoMC(k, m, p, alfa)
        K = r.tangente                                         # ∂(N, Mx, My)/∂(ε0, φx, φy)
        dphi = np.array([0.0, k * math.cos(alfa), -k * math.sin(alfa)])   # ∂(ε0, φx, φy)/∂α
        dn = np.array([K[0, 0], K[0] @ dphi]) / escala_n
        dmp = np.array([K[1, 0] * cb - K[2, 0] * sb, (K[1] @ dphi) * cb - (K[2] @ dphi) * sb]) / escala_m
        J = np.vstack([dn, dmp])
        if abs(np.linalg.det(J)) < 1e-300:
            raise SemEquilibrio("tangente singular (seção toda plastificada ou fora da capacidade)")
        d = np.linalg.solve(J, -f)
        passo, normaf = 1.0, np.linalg.norm(f)
        while passo > 1e-8:
            e_n, a_n = e0 + passo * d[0], alfa + passo * d[1]
            r2 = esforcos(secao, _plano(e_n, k, a_n))
            f2 = np.array([(r2.n - n) / escala_n, (r2.mx * cb - r2.my * sb) / escala_m])
            if np.linalg.norm(f2) < normaf:
                break
            passo *= 0.5
        if passo <= 1e-8:
            raise SemEquilibrio("sem equilíbrio nesta curvatura")
        e0, alfa = e_n, a_n
    raise SemEquilibrio("Newton não convergiu")


def _vertices(secao: SecaoConcreto) -> tuple[list, list]:
    """(x, y) dos vértices de `secao.extremos()` em listas de float, guardados na seção (PG.45)."""
    chave = tuple(map(id, secao.contornos))
    g = secao.__dict__.get("_vertices_excesso")
    if g is None or g[0] != chave:
        v = secao.extremos()
        g = (chave, (v[:, 0].astype(float).tolist(), v[:, 1].astype(float).tolist()))
        secao.__dict__["_vertices_excesso"] = g
    return g[1]


def _excesso(secao: SecaoConcreto, p: PlanoDeformacao) -> float:
    """Maior razão aos limites de ruína da 17.2.2 menos 1 (≥ 0 quando a curvatura passou da última):
    εc,máx/εcu na borda; −εs,mín/10‰ na barra mais tracionada; ε(zC)/εc2 no ponto do pivô C, a (1 − εc2/εcu)·h
    da borda mais comprimida, medido na direção do gradiente de deformação (governa no domínio 5)."""
    c = secao.concreto
    # PG.45 (12/12/2026): tudo em escalares, com os vértices guardados na seção: cada conta é a do numpy elemento a
    # elemento (ε = e0 + φx·y + φy·x; z = (x·φy + y·φx)/k), na mesma ordem; o máximo e o mínimo são os mesmos números.
    # e_c fica numpy.float64 como antes (vinha do z.max() do numpy). ~9 % dos pilares da OBRA-3 com o núcleo Rust.
    vx, vy = _vertices(secao)
    e0, fx, fy = float(p.e0), float(p.phi_x), float(p.phi_y)
    ec = max([e0 + fx * y + fy * x for x, y in zip(vx, vy)])
    # PG.43 (11/12/2026): ε em cada barra com a conta de `p.em` em escalares (e0 + φx·y + φy·x, a mesma ordem e o mesmo
    # valor do numpy em 0-d), sem uma chamada ao numpy por barra (6 % dos pilares da OBRA-3 estavam aqui)
    es = min((e0 + fx * float(b.y) + fy * float(b.x) for b in secao.barras), default=0.0)
    k = math.hypot(p.phi_x, p.phi_y)
    if k > 0.0:
        z = [(x * fy + y * fx) / k for x, y in zip(vx, vy)]
        zmax, zmin = max(z), min(z)
        z_c = np.float64(zmax) - (1.0 - c.eps_c2 / c.eps_cu) * (np.float64(zmax) - np.float64(zmin))
        e_c = p.e0 + k * z_c
    else:
        e_c = p.e0
    return max(ec / c.eps_cu, -es / EPS_SU, e_c / c.eps_c2) - 1.0


def curvatura_ultima(secao: SecaoConcreto, n: float, beta: float) -> PontoMC:
    """Ponto da curva em que a seção chega ao limite de deformação (εcu no concreto, −10‰ no aço ou εc2 no
    ponto do pivô C, 17.2.2)."""
    k_hi = (secao.concreto.eps_cu + EPS_SU) / _altura(secao, beta)
    ult = None
    for _ in range(8):                             # a curvatura última pode passar de (εcu + 10‰)/h
        a = exc_a = None
        n_pts = 0
        for b in _pontos_da_curva(secao, n, beta, 20, k_hi, False):      # VI.11g7: só até o intervalo que passa do limite
            n_pts, exc_b = n_pts + 1, _excesso(secao, b.plano)
            if a is not None and exc_a < 0.0 <= exc_b:
                ult = (a, b)
                break
            a, exc_a = b, exc_b
        if ult is not None or n_pts < 21:
            break
        k_hi *= 2.0
    if ult is None:
        raise SemEquilibrio("limite de deformação não alcançado")
    a, b = ult
    estado = {}

    def g(k):
        q = ponto_com_curvatura(secao, n, beta, k, inicial=estado.get("x", (a.plano.e0, a.alfa)))
        estado["x"], estado["p"] = (q.plano.e0, q.alfa), q
        return _excesso(secao, q.plano)

    k = brentq(g, a.curvatura, b.curvatura, xtol=1e-14, rtol=1e-13)
    return ponto_com_curvatura(secao, n, beta, k, inicial=estado["x"])


def curva_momento_curvatura(secao: SecaoConcreto, n: float, beta: float, n_pontos: int = 40,
                            k_max: float | None = None, parar_no_limite: bool = True) -> list[PontoMC]:
    """Curva M × 1/r de 0 até a curvatura última (ou até k_max), em pontos igualmente espaçados."""
    if k_max is None:
        k_max = curvatura_ultima(secao, n, beta).curvatura
    return list(_pontos_da_curva(secao, n, beta, n_pontos, k_max, parar_no_limite))


def _pontos_da_curva(secao: SecaoConcreto, n: float, beta: float, n_pontos: int, k_max: float, parar_no_limite: bool):
    """Os pontos da curva, um a um: quem procura um intervalo para nele, sem calcular o resto (VI.11g7)."""
    x = None
    for k in np.linspace(0.0, k_max, n_pontos + 1):
        try:
            q = ponto_com_curvatura(secao, n, beta, float(k), inicial=x)
        except SemEquilibrio:
            break
        if parar_no_limite and _excesso(secao, q.plano) > 1e-9:
            break
        yield q
        x = (q.plano.e0, q.alfa)


def _altura(secao: SecaoConcreto, beta: float) -> float:
    """Altura da seção na direção da flexão: extensão do concreto na direção (cos β, sin β) em (x, y), a mesma
    convenção de θ do `elu` (momento na direção β comprime o lado de z = x·cosβ + y·sinβ máximo)."""
    v = secao.extremos()
    z = v[:, 0] * math.cos(beta) + v[:, 1] * math.sin(beta)
    return float(z.max() - z.min())


@dataclass(frozen=True)
class RigidezSecante:
    m_rd: float             # kN·m, em N = NRd com o diagrama de ELU
    curvatura_b: float      # 1/m, ponto B
    ei_sec: float           # kN·m²
    kappa: float            # adimensional
    ponto_b: PontoMC


def rigidez_secante(secao: SecaoConcreto, n_rd: float, beta: float, gama_f3: float = GAMA_F3) -> RigidezSecante:
    """(EI)sec e κsec pela Figura 15.1 (15.3.1), para N = NRd e momento na direção β.

    `secao` pode vir com qualquer diagrama: as duas curvas são montadas com cópias da seção nos diagramas de ELU
    e de 2ª ordem."""
    elu = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_ELU, fluencia=0.0))
    seg = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_SEGUNDA_ORDEM))
    r = momento_resistente(elu, n_rd, beta)
    m_rd = r.mx * math.sin(beta) + r.my * math.cos(beta)
    alvo = m_rd / gama_f3
    n_c = n_rd / gama_f3
    par = a = None
    for b in _pontos_da_curva(seg, n_c, beta, 40, curvatura_ultima(seg, n_c, beta).curvatura, True):
        if a is not None and a.momento <= alvo <= b.momento:
            par = (a, b)
            break
        a = b
    if par is None:
        raise SemEquilibrio("a curva de 2ª ordem não alcança MRd/γf3")
    a, b = par
    estado = {"x": (a.plano.e0, a.alfa)}

    def g(k):
        q = ponto_com_curvatura(seg, n_c, beta, k, inicial=estado["x"])
        estado["x"] = (q.plano.e0, q.alfa)
        return q.momento - alvo

    k_b = brentq(g, a.curvatura, b.curvatura, xtol=1e-15, rtol=1e-13)
    pb = ponto_com_curvatura(seg, n_c, beta, k_b, inicial=estado["x"])
    ei = alvo / k_b
    h = _altura(secao, beta)
    kappa = ei / (secao.area * h * h * secao.concreto.fcd)
    return RigidezSecante(m_rd, k_b, ei, kappa, pb)
