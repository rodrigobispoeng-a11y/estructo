"""ES.4 (28/11/2026, otimização geral pedida pelo Eng. Rodrigo): `integracao.resultantes` e `resultantes_varios`
com menos chamadas ao numpy dão o MESMO valor, bit a bit, que a conta original (oráculo: o `_integrais_concreto` com
grau 1 e o laço das barras como estavam antes, reproduzidos aqui), em planos de ruína de todas as direções e de todos
os pivôs, para seções retangular, circular, em L e vazada, com C30 (n = 2, inteiro), C70 (n fracionário), diagrama de
2ª ordem com fluência, estádio II e concreto descontado nas barras."""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.concreto.secao import elu
from estructo.concreto.secao import integracao as itg
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.integracao import PlanoDeformacao
from estructo.concreto.secao.materiais import (
    DIAGRAMA_ESTADIO_II,
    DIAGRAMA_SEGUNDA_ORDEM,
    Aco,
    Concreto,
)


def _original(secao, plano):
    """A conta de `resultantes` antes do ES.4 (oráculo do teste)."""
    conc = secao.concreto
    i_sig = itg._integrais_concreto(secao, plano, itg._Funcao(conc.tensao, float(conc.n).is_integer()),
                                    conc.quebras(), grau=1)
    n, mx, my = i_sig[0, 0], i_sig[0, 1], i_sig[1, 0]
    for aco, (x, y, a) in itg._barras_por_aco(secao).items():
        e = plano.e0 + plano.phi_x * y + plano.phi_y * x
        sig = np.asarray(aco.tensao(e), dtype=float)
        if secao.descontar_concreto_nas_barras:
            sig = sig - np.asarray(conc.tensao(e), dtype=float)
        f = sig * a
        n, mx, my = n + float(f.sum()), mx + float((f * y).sum()), my + float((f * x).sum())
    return float(n), float(mx), float(my)


def _barras_retangulo(b, h, nx, ny, c=0.04, phi=16.0, aco=None):
    aco = aco or Aco()
    xs, ys = np.linspace(-b / 2 + c, b / 2 - c, nx), np.linspace(-h / 2 + c, h / 2 - c, ny)
    pts = {(float(x), float(y)) for x in xs for y in (ys[0], ys[-1])} | {(float(x), float(y)) for y in ys
                                                                          for x in (xs[0], xs[-1])}
    return [Barra(x, y, phi, aco) for x, y in sorted(pts)]


def _secoes():
    c30, c70 = Concreto(30.0), Concreto(70.0)
    ret = SecaoConcreto.retangular(c30, 0.20, 0.60, _barras_retangulo(0.20, 0.60, 2, 5))
    yield "retangular C30", ret
    yield "retangular C70", replace(ret, concreto=c70)
    yield "2ª ordem com fluência", replace(ret, concreto=Concreto(30.0, diagrama=DIAGRAMA_SEGUNDA_ORDEM,
                                                                      fluencia=0.8))
    yield "estádio II", replace(ret, concreto=Concreto(30.0, diagrama=DIAGRAMA_ESTADIO_II, modulo_linear=26000.0))
    yield "descontando o concreto", replace(ret, descontar_concreto_nas_barras=True)
    dois_acos = _barras_retangulo(0.30, 0.30, 3, 3) + [Barra(0.0, 0.0, 10.0, Aco(fyk=600.0))]
    yield "dois aços", SecaoConcreto.retangular(c30, 0.30, 0.30, dois_acos)
    r = 0.25
    circ = [Barra(r * 0.8 * math.cos(2 * math.pi * k / 8), r * 0.8 * math.sin(2 * math.pi * k / 8), 20.0)
            for k in range(8)]
    yield "circular", SecaoConcreto.circular(c30, 2 * r, circ, lados=32)
    em_l = [(-0.30, -0.30), (0.30, -0.30), (0.30, -0.10), (-0.10, -0.10), (-0.10, 0.30), (-0.30, 0.30)]
    barras_l = [Barra(x, y, 12.5) for x, y in [(-0.26, -0.26), (0.26, -0.26), (0.26, -0.14), (-0.14, -0.14),
                                              (-0.14, 0.26), (-0.26, 0.26)]]
    yield "em L", SecaoConcreto(c30, [em_l], barras=barras_l)
    furo = [(-0.20, -0.20), (0.20, -0.20), (0.20, 0.20), (-0.20, 0.20)]
    caixa = [(-0.40, -0.40), (0.40, -0.40), (0.40, 0.40), (-0.40, 0.40)]
    yield "vazada", SecaoConcreto(c30, [caixa], furos=[furo], barras=_barras_retangulo(0.80, 0.80, 4, 4))


SECOES = list(_secoes())
THETAS = [0.0, math.pi / 2, math.pi, 1.5 * math.pi, 0.3, 2.0, 4.1, 5.9, math.pi / 4]
TS = [float(t) for t in np.linspace(0.0, 3.0, 13)] + [0.37, 1.234567, 2.9999, 2.71]


@pytest.mark.parametrize("nome,secao", SECOES, ids=[n for n, _ in SECOES])
def test_resultantes_igual_bit_a_bit_a_conta_original(nome, secao):
    planos = [elu.plano_de_ruina(secao, th, t) for th in THETAS for t in TS]
    planos += [PlanoDeformacao(0.001), PlanoDeformacao(-0.002, 0.0, 0.0), PlanoDeformacao(0.001, 1e-3, -2e-3)]
    for p in planos:
        assert itg.resultantes(secao, p) == _original(secao, p), (nome, p)


@pytest.mark.parametrize("nome,secao", SECOES, ids=[n for n, _ in SECOES])
def test_resultantes_varios_igual_bit_a_bit(nome, secao):
    for th in THETAS:
        planos = [elu.plano_de_ruina(secao, th, t) for t in TS]
        assert itg.resultantes_varios(secao, planos) == [_original(secao, p) for p in planos], (nome, th)
    assert itg.resultantes_varios(secao, []) == []
    um = [elu.plano_de_ruina(secao, 0.3, 1.5)]
    assert itg.resultantes_varios(secao, um) == [_original(secao, um[0])]


def _esforcos_original(secao, plano):
    """`integracao.esforcos` antes do PG.3: duas passadas, uma para a tensão e outra para a tangente (oráculo)."""
    conc = secao.concreto
    inteiro = float(conc.n).is_integer()
    i_sig = itg._integrais_concreto(secao, plano, itg._Funcao(conc.tensao, inteiro), conc.quebras())
    i_tan = itg._integrais_concreto(secao, plano, itg._Funcao(conc.tangente, inteiro), conc.quebras())
    n, mx, my, K = itg._montar(i_sig, i_tan)
    nb, mxb, myb, Kb = itg._barras(secao, plano)
    return n + nb, mx + mxb, my + myb, K + Kb


@pytest.mark.parametrize("nome,secao", SECOES, ids=[n for n, _ in SECOES])
def test_esforcos_numa_passada_igual_bit_a_bit(nome, secao):
    """PG.3 (28/11/2026): tensão e tangente do concreto numa passada só dão os mesmos floats (N, M e a matriz
    tangente) que as duas passadas de antes, em planos de ruína de todas as direções e em planos de serviço."""
    planos = [elu.plano_de_ruina(secao, th, t) for th in THETAS for t in TS]
    planos += [PlanoDeformacao(0.001), PlanoDeformacao(-0.002, 0.0, 0.0), PlanoDeformacao(0.001, 1e-3, -2e-3),
               PlanoDeformacao(-0.0004, 2e-4, 5e-4)]
    for p in planos:
        r, o = itg.esforcos(secao, p), _esforcos_original(secao, p)
        assert (r.n, r.mx, r.my) == o[:3], (nome, p)
        assert r.tangente.tobytes() == o[3].tobytes(), (nome, p)
