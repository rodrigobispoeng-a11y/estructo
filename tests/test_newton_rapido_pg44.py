"""PG.44: o Newton do equilíbrio com o resíduo direto do núcleo e a norma sqrt(x·x) dá, bit a bit, o mesmo plano, as
mesmas iterações, a mesma norma e a mesma tangente que a versão anterior (o oráculo é o Newton antigo, copiado aqui,
sobre a `esforcos` em Python)."""
from __future__ import annotations

import random

import numpy as np

from estructo.concreto.secao import equilibrio as eq, integracao as it
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.integracao import PlanoDeformacao
from estructo.concreto.secao.materiais import DIAGRAMA_SEGUNDA_ORDEM, Concreto


def _newton_antigo(secao, alvo, x, w, k_reg, tol, max_iter):
    def residuo(v):
        r = it.esforcos(secao, PlanoDeformacao(*v))
        return np.array([r.n, r.mx, r.my]) - alvo, r.tangente

    res, K = residuo(x)
    norma = float(np.linalg.norm(res * w))
    for i in range(1, max_iter + 1):
        if norma < tol:
            return x, True, i - 1, norma, K
        dx = np.linalg.solve(K + k_reg, -res)
        passo = 1.0
        while True:
            x_novo = x + passo * dx
            res_novo, K_novo = residuo(x_novo)
            norma_nova = float(np.linalg.norm(res_novo * w))
            if norma_nova < (1.0 - 1e-4 * passo) * norma or passo < 1e-6:
                break
            passo *= 0.5
        if passo < 1e-6 and norma_nova >= norma:
            return x, False, i, norma, K
        x, res, K, norma = x_novo, res_novo, K_novo, norma_nova
    return x, norma < tol, max_iter, norma, K


def _bits(r):
    x, ok, n, norma, K = r
    return x.tobytes(), ok, n, type(norma), np.float64(norma).tobytes(), K.tobytes()


def test_newton_igual_ao_antigo():
    rnd = random.Random(44)
    barras = [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.21, 0.0, 0.21)]
    for conc in (Concreto(30.0), Concreto(25.0, diagrama=DIAGRAMA_SEGUNDA_ORDEM, fluencia=0.5)):
        s = SecaoConcreto.retangular(conc, 0.2, 0.5, barras)
        fn, fm = eq._escala(s)
        w = np.array([1.0 / fn, 1.0 / fm, 1.0 / fm])
        k_reg = 1e-9 * eq._rigidez_inicial(s)
        for _ in range(150):
            alvo = np.array([rnd.uniform(-200, 1500), rnd.uniform(-80, 80), rnd.uniform(-40, 40)])
            x0 = np.array([1e-4, 0.0, 0.0]) if rnd.random() < 0.3 else np.array(
                [rnd.uniform(-1e-3, 2e-3), rnd.uniform(-0.01, 0.01), rnd.uniform(-0.01, 0.01)])
            novo = eq._newton(s, alvo, x0, w, k_reg, 1e-11, 40, tangente=True)
            assert _bits(novo) == _bits(_newton_antigo(s, alvo, x0, w, k_reg, 1e-11, 40))
