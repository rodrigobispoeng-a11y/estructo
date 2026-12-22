"""Equilíbrio da seção (U.3, proposta 3.3): plano de deformação (ε0, φx, φy) para esforços (N, Mx, My) dados.

Newton-Raphson com a tangente analítica do núcleo e busca linear por retrocesso sobre a norma do resíduo
adimensional (N por fcd·A, momentos por fcd·A·r, r = raio de giração médio). Serve à verificação, ao M-1/r (U.4)
e ao método geral (U.7). Não limita as deformações aos pivôs: quem precisa do ELU usa `elu`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

from estructo.concreto.secao.geometria import SecaoConcreto
from estructo.concreto.secao.integracao import PlanoDeformacao, _geometria, _secao_nucleo, esforcos
from estructo.geometria.nucleo import lacos_linalg


@dataclass(frozen=True)
class ResultadoEquilibrio:
    plano: PlanoDeformacao
    convergiu: bool
    iteracoes: int
    residuo: float          # norma adimensional final


def _escala(secao: SecaoConcreto) -> tuple[float, float]:
    a, sx, sy, ixx, iyy, _ = secao.momentos_de_area()
    yc, xc = sx / a, sy / a                      # Sx = ∫y, Sy = ∫x
    r = math.sqrt(max((ixx - a * yc ** 2 + iyy - a * xc ** 2) / (2.0 * a), 1e-12))
    f = secao.concreto.sigma_pico * a
    return f, f * r


def _rigidez_inicial(secao: SecaoConcreto) -> np.ndarray:
    """Matriz geométrica da seção bruta com o módulo tangente inicial da parábola (n·σpico/εc2): usada só para
    regularizar a tangente quando ela fica singular (concreto todo tracionado e barras escoadas)."""
    a, sx, sy, ixx, iyy, ixy = secao.momentos_de_area()
    c = secao.concreto
    e0 = c.n * c.sigma_pico / c.eps_c2
    return e0 * np.array([[a, sx, sy], [sx, ixx, ixy], [sy, ixy, iyy]])


def _newton(secao, alvo, x, w, k_reg, tol, max_iter, tangente: bool = False):
    """Newton com busca linear. `tangente` (PG.37): devolve também a tangente da seção no x devolvido (a mesma
    `esforcos(...).tangente` que quem chama refaria nesse plano)."""
    # PG.44 (11/12/2026): com a seção no núcleo compilado, o resíduo sai direto dele (sem o `PlanoDeformacao`, o
    # `Esforcos` e a chave da `_geometria` a cada avaliação) e a norma é a do `np.linalg.norm` de um vetor real,
    # sqrt(x·x), sem o despacho dele. Mesmos números, mesma ordem: igual bit a bit.
    rs = _secao_nucleo(secao, _geometria(secao))

    def residuo(v):
        if rs is not None:
            r = rs.esforcos(v[0], v[1], v[2])
            if r is not None:
                return np.array(r[:3]) - alvo, np.array(r[3]).reshape(3, 3)
        r = esforcos(secao, PlanoDeformacao(*v))
        return np.array([r.n, r.mx, r.my]) - alvo, r.tangente

    def _norma(x):
        return math.sqrt(float(x.dot(x)))

    res, K = residuo(x)
    # PG.46 (12/12/2026): o laço inteiro no núcleo, com o solve e o ddot do próprio numpy (nucleo.lacos_linalg);
    # se ele parar (plano uniforme na busca, sistema singular), o laço abaixo refaz tudo a partir do mesmo x.
    linalg = lacos_linalg() if rs is not None else None
    if linalg is not None:
        r = rs.newton(alvo.tolist(), x.tolist(), res.tolist(), np.asarray(K).ravel().tolist(), w.tolist(),
                      k_reg.ravel().tolist(), tol, max_iter, linalg[0], linalg[1])
        if r is not None:
            xs, ok, it, norma, ks = r
            xs = np.array(xs)
            if tangente:
                return xs, ok, it, norma, np.array(ks).reshape(3, 3)
            return xs, ok, it, norma
    norma = _norma(res * w)
    for it in range(1, max_iter + 1):
        if norma < tol:
            return (x, True, it - 1, norma, K) if tangente else (x, True, it - 1, norma)
        Kr = K + k_reg
        dx = np.linalg.solve(Kr, -res)
        passo = 1.0
        while True:
            x_novo = x + passo * dx
            res_novo, K_novo = residuo(x_novo)
            norma_nova = _norma(res_novo * w)
            if norma_nova < (1.0 - 1e-4 * passo) * norma or passo < 1e-6:
                break
            passo *= 0.5
        if passo < 1e-6 and norma_nova >= norma:
            return (x, False, it, norma, K) if tangente else (x, False, it, norma)
        x, res, K, norma = x_novo, res_novo, K_novo, norma_nova
    return (x, norma < tol, max_iter, norma, K) if tangente else (x, norma < tol, max_iter, norma)


def _minimos_quadrados(secao, alvo, x, w, tol):
    """Região de confiança (least_squares, trf) sobre o resíduo adimensional, a partir de x."""
    def f(v):
        r = esforcos(secao, PlanoDeformacao(*v))
        return (np.array([r.n, r.mx, r.my]) - alvo) * w

    def jac(v):
        return esforcos(secao, PlanoDeformacao(*v)).tangente * w[:, None]

    sol = least_squares(f, x, jac=jac, xtol=1e-15, ftol=1e-15, gtol=1e-15, max_nfev=500)
    norma = float(np.linalg.norm(f(sol.x)))
    return sol.x, norma < tol, int(sol.nfev), norma


def _partidas_de_ruina(secao, alvo):
    """Planos de partida perto da solução: o plano de ruína no N e na direção do momento solicitante, escalado
    (a solução de um ponto interno costuma estar entre o plano nulo e o de ruína)."""
    from estructo.concreto.secao.elu import ForaDaCurva, momento_resistente, plano_de_ruina
    try:
        r = momento_resistente(secao, float(alvo[0]), math.atan2(alvo[1], alvo[2]))
    except (ForaDaCurva, ValueError):
        return []
    p = plano_de_ruina(secao, r.theta, r.t)
    base = np.array([p.e0, p.phi_x, p.phi_y])
    return [f * base for f in (1.0, 0.9, 0.7, 0.5)]


def equilibrio(secao: SecaoConcreto, n: float, mx: float, my: float, inicial: PlanoDeformacao | None = None,
               tol: float = 1e-10, max_iter: int = 60) -> ResultadoEquilibrio:
    """Plano de deformação em equilíbrio com (N, Mx, My) em kN e kN·m (compressão positiva).

    Newton com a tangente analítica mais uma regularização mínima (1e-9 da rigidez inicial bruta, que só pesa
    quando a tangente é singular); se não convergir direto, continuação em carga: (N, Mx, My)·λ com λ crescendo
    de 0 a 1 em passos que se dividem ao falhar, cada um partindo do plano do anterior; se ainda falhar (flexo-
    tração com barras escoadas, tangente singular no caminho), região de confiança a partir do último plano e de
    planos de ruína escalados no N e na direção do momento. Fora da capacidade, `convergiu` é falso."""
    fn, fm = _escala(secao)
    w = np.array([1.0 / fn, 1.0 / fm, 1.0 / fm])
    alvo = np.array([n, mx, my])
    k_reg = 1e-9 * _rigidez_inicial(secao)
    x0 = np.array([1e-4, 0.0, 0.0]) if inicial is None else np.array([inicial.e0, inicial.phi_x, inicial.phi_y])
    x, ok, it, norma = _newton(secao, alvo, x0, w, k_reg, tol, max_iter)
    total = it
    if not ok:                                   # continuação em carga a partir do plano nulo
        x, lam, passo = np.zeros(3), 0.0, 0.25
        while lam < 1.0 and passo > 1e-4:
            alvo_i = min(lam + passo, 1.0) * alvo
            xi, ok_i, it_i, norma = _newton(secao, alvo_i, x, w, k_reg, tol, max_iter)
            total += it_i
            if ok_i:
                x, lam = xi, min(lam + passo, 1.0)
                passo = min(passo * 1.5, 1.0 - lam) if lam < 1.0 else passo
            else:
                passo *= 0.5
        ok = lam >= 1.0
    if not ok:                                   # aço escoado e concreto tracionado: tangente singular em parte do
        for x0 in [x] + _partidas_de_ruina(secao, alvo):        # caminho; região de confiança de partidas melhores
            xi, ok, it, norma_i = _minimos_quadrados(secao, alvo, x0, w, tol)
            total += it
            if ok:
                x, norma = xi, norma_i
                break
    return ResultadoEquilibrio(PlanoDeformacao(*x), ok, total, norma)
