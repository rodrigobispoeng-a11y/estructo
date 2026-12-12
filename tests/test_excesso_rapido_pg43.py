"""PG.43: `momento_curvatura._excesso` com a deformação das barras em escalares dá o mesmo valor, bit a bit, que a
conta antiga com `PlanoDeformacao.em` por barra (o oráculo é a própria conta antiga, escrita aqui)."""
from __future__ import annotations

import math
import random

import numpy as np

from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.integracao import PlanoDeformacao
from estructo.concreto.secao.materiais import Concreto
from estructo.concreto.secao.momento_curvatura import EPS_SU, _excesso


def _antigo(secao, p):
    c = secao.concreto
    v = secao.extremos()
    ec = float(np.max(p.em(v[:, 0], v[:, 1])))
    es = min((float(p.em(b.x, b.y)) for b in secao.barras), default=0.0)
    k = math.hypot(p.phi_x, p.phi_y)
    if k > 0.0:
        z = (v[:, 0] * p.phi_y + v[:, 1] * p.phi_x) / k
        z_c = z.max() - (1.0 - c.eps_c2 / c.eps_cu) * (z.max() - z.min())
        e_c = p.e0 + k * z_c
    else:
        e_c = p.e0
    return max(ec / c.eps_cu, -es / EPS_SU, e_c / c.eps_c2) - 1.0


def test_excesso_igual_a_conta_antiga():
    r = random.Random(43)
    barras = [Barra(x, y, 16.0) for x in (-0.06, 0.0, 0.06) for y in (-0.21, 0.21)] + [Barra(0, 0.0, 10.0)]
    secoes = [SecaoConcreto.retangular(Concreto(30.0), 0.2, 0.5, barras), SecaoConcreto.retangular(Concreto(25.0), 0.3, 0.3),
              SecaoConcreto.circular(Concreto(30.0), 0.4, barras[:2], lados=24)]
    for _ in range(20000):
        s = r.choice(secoes)
        v = [r.uniform(-0.01, 0.01), r.choice([0.0, -0.0, r.uniform(-0.05, 0.05)]), r.uniform(-0.05, 0.05)]
        p = PlanoDeformacao(*(np.array(v) if r.random() < 0.5 else v))
        a, b = _excesso(s, p), _antigo(s, p)
        assert type(a) is type(b) and np.float64(a).tobytes() == np.float64(b).tobytes()
