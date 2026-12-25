"""PG.81: a envoltória de M deslocada de aℓ e a distância do ponto ao polígono no núcleo compilado dão, bit a bit, a
resposta da referência em Python; e as células do capitel procuradas só na faixa de x do ponto são as de sempre.

Oráculo: as próprias funções em Python (com o núcleo desligado no módulo) em casos sorteados com semente fixa, e contas
à mão."""
import math
import os
import random
from types import SimpleNamespace as NS

import numpy as np
import pytest

from estructo.analitico import grelha as gr
from estructo.analitico import portico as po
from estructo.geometria import nucleo
from estructo.vigas import dimensionamento as dm

if nucleo.modulo() is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
precisa = pytest.mark.skipif(dm._JANELAS_RS is None, reason="estructo_nucleo (Rust) não compilado neste ambiente")


def _viga(rnd):
    """(envoltória, faixas dos vãos, aℓ): estações com saltos (o mesmo x duas vezes, ou a menos de TOL), 1 a 4 vãos."""
    n = rnd.randint(1, 4)
    eixos = [0.0]
    for _ in range(n):
        eixos.append(eixos[-1] + rnd.uniform(0.5, 7.0))
    xs = {rnd.uniform(-0.2, 0.0), eixos[-1] + rnd.uniform(0.0, 0.2), *eixos[1:-1]}
    xs |= {rnd.uniform(0.0, eixos[-1]) for _ in range(rnd.randint(0, 40))}
    xs = sorted([*xs, *rnd.sample(sorted(xs), min(len(xs), 3)), *(x + 5e-10 for x in rnd.sample(sorted(xs), 1))])
    ys = [rnd.choice([0.0, -0.0, round(rnd.uniform(-50, 50), 1), rnd.uniform(-50, 50)]) for _ in xs]
    env = NS(x=tuple(xs), m_max=tuple(ys), m_min=tuple(y - rnd.choice([0.0, 10.0]) for y in ys))
    faixas = [(-math.inf if i == 0 else eixos[i], math.inf if i == n - 1 else eixos[i + 1], i) for i in range(n)]
    return env, faixas, {i: rnd.choice([0.0, 0.25, rnd.uniform(0.0, 1.0)]) for i in range(n)}


def _decalada(monkeypatch, env, faixas, a_l, nucleo_ligado):
    with monkeypatch.context() as m:
        m.setattr(dm, "_dominios", lambda _e: faixas)
        if not nucleo_ligado:
            m.setattr(dm, "_JANELAS_RS", None)
        return dm.envoltoria_decalada(env, None, a_l)


@precisa
def test_envoltoria_decalada_igual_bit_a_bit(monkeypatch):
    rnd = random.Random(81)
    for _ in range(400):
        caso = _viga(rnd)
        env, faixas, a_l = caso
        assert repr(_decalada(monkeypatch, *caso, True)) == repr(_decalada(monkeypatch, *caso, False))
        assert dm._JANELAS_RS(env.x, env.m_max, [(a, b, a_l[k]) for a, b, k in faixas], [0.1], True) is not None


@pytest.mark.parametrize("ligado", [False, pytest.param(True, marks=precisa)])
def test_envoltoria_decalada_a_mao(monkeypatch, ligado):
    # um vão de 4 m, M linear por trechos 0 → 20 → 0 kN·m, aℓ = 0,5 m: patamar de 20 entre 1,5 e 2,5 e 5 em x = 0
    env = NS(x=(0.0, 2.0, 4.0), m_max=(0.0, 20.0, 0.0), m_min=(0.0, 0.0, 0.0))
    r = _decalada(monkeypatch, env, [(-math.inf, math.inf, 0)], {0: 0.5}, ligado)
    assert r.x == (0.0, 0.5, 1.5, 2.0, 2.5, 3.5, 4.0)
    assert r.m_max == (5.0, 10.0, 20.0, 20.0, 20.0, 10.0, 5.0) and r.m_min == (0.0,) * 7


@precisa
def test_janela_que_o_nucleo_devolve_a_referencia():
    f, x, y = [(-math.inf, math.inf, 0.5)], (0.0, 1.0), (1.0, 2.0)
    assert dm._JANELAS_RS(x, y, f, [0.5], True) == [2.0]
    for args in (((0.0, 1), y, f, [0.5]), (x, (1.0, np.float64(2.0)), f, [0.5]), ((1.0, 0.0), y, f, [0.5]), ((), (), f, [0.5]),
                 (x, y, [(0.0, 1.0, np.float64(0.5))], [0.5]), (x, y, f, [1]), (x, y, f, [math.nan]), (x, y, [], [0.5]),
                 ([0.0, 1.0], y, f, [0.5])):
        assert dm._JANELAS_RS(*args, True) is None


@precisa
@pytest.mark.parametrize("modulo", [gr, po])
def test_distancia_ao_poligono_igual_bit_a_bit(modulo, monkeypatch):
    rnd = random.Random(82)
    casos = []
    for _ in range(3000):
        n = rnd.choice([1, 2, 3, 4, 4, 4, 8, 20])
        r = rnd.uniform(0.1, 3.0)
        poli = [(1.0 + r * math.cos(2 * math.pi * k / n), 2.0 + r * rnd.uniform(0.5, 1.0) * math.sin(2 * math.pi * k / n))
                for k in range(n)]
        if rnd.random() < 0.5:
            poli = [(round(x, 1), round(y, 1)) for x, y in poli]           # nos eixos, com vértices repetidos
        poli = tuple(poli) if rnd.random() < 0.3 else poli
        a, b = rnd.choice(poli), rnd.choice(poli)
        casos.append((rnd.choice([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), (a[0] + 1e-6, a[1]),
                                  (rnd.uniform(-3, 5), rnd.uniform(-3, 5))]), poli))
    com = [modulo._distancia_poligono(p, q) for p, q in casos]
    assert all(modulo._DISTANCIA_RS(p, q) is not None for p, q in casos)
    monkeypatch.setattr(modulo, "_DISTANCIA_RS", None)
    assert [repr(v) for v in com] == [repr(modulo._distancia_poligono(p, q)) for p, q in casos]
    assert 200 < sum(v == 0.0 for v in com) < 2800


@precisa
def test_distancia_ao_poligono_devolve_a_referencia_o_que_nao_e_float():
    q = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    assert gr._DISTANCIA_RS((2.0, 0.5), q) == 1.0 and gr._DISTANCIA_RS((0.5, 0.5), q) == 0.0
    for p, poli in (((2, 0.5), q), ((np.float64(2.0), 0.5), q), ((2.0, 0.5, 0.0), q), ((2.0, 0.5), []), ((2.0, 0.5), [(0, 0), (1, 1)]),
                    ((2.0, 0.5), np.array(q)), ((math.inf, 0.0), q), ((2.0, 0.5), [(*v, 0.0) for v in q])):
        assert gr._DISTANCIA_RS(p, poli) is None


def test_celulas_do_capitel_na_faixa_do_ponto():
    """`secao_no_macico`: a nervura entre células sem fôrma, com as células em ordem de x, contra a busca em todas."""
    rnd = random.Random(83)
    e = 0.61
    achou = 0
    for _ in range(60):
        celulas = [(round(i * e, 9), round(j * e, 9)) for i in range(8) for j in range(8) if rnd.random() < 0.2]
        g = NS(_nerv={"intereixo": {"x": e, "y": e}, "secoes": {"x": NS(bw_medio=0.1), "y": NS(bw_medio=0.1)}},
               _macico={"caixas": [], "fixas": {}, "celulas": celulas, "celulas_por_x": sorted(celulas), "todas": False},
               secao_nervura=lambda s, e: "T", p=lambda c: 100.0)
        for _ in range(60):
            d = rnd.choice("xy")
            m = (rnd.randrange(-2, 18) * e / 2 + rnd.choice([0.0, 1e-6, -1e-6, 0.1]), rnd.randrange(-2, 18) * e / 2)
            lados = [(m[0] + s * e / 2, m[1]) if d == "y" else (m[0], m[1] + s * e / 2) for s in (-1, 1)]
            todas = any(abs(p[0] - a) < e and abs(p[1] - b) < e and abs(p[0] - a) <= e / 2 + 1e-6 and abs(p[1] - b) <= e / 2 + 1e-6
                        for p in lados for a, b in celulas)
            assert (gr._Gerador.secao_no_macico(g, None, m, d, 0.0) is not None) == todas
            achou += todas
    assert 300 < achou < 3300
