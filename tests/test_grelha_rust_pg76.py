"""PG.76: `grelha._dentro` e `grelha._intervalos` no núcleo compilado dão, bit a bit, a resposta da referência em Python.

Oráculo: as próprias funções em Python (com o núcleo desligado no módulo), em casos sorteados com semente fixa: linhas
que passam pelos vértices, correm sobre os lados, faces coladas, obstáculos fora da reta, direções inclinadas."""
import math
import os
import random
import struct

import numpy as np
import pytest

from estructo.analitico import grelha as gr
from estructo.geometria import nucleo

if nucleo.modulo() is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
precisa = pytest.mark.skipif(gr._DENTRO_RS is None, reason="estructo_nucleo (Rust) não compilado neste ambiente")


def _bits(trechos):
    assert all(type(v) is float for t in trechos for v in t)
    return [struct.pack("<2d", *t) for t in trechos]


@pytest.fixture
def referencia(monkeypatch):
    def rodar(funcao, *args, **kw):
        with monkeypatch.context() as m:
            m.setattr(gr, "_DENTRO_RS", None)
            m.setattr(gr, "_INTERVALOS_RS", None)
            return funcao(*args, **kw)
    return rodar


def _retangulo(rnd, cx, cy, a, b, giro=0.0):
    c, s = math.cos(giro), math.sin(giro)
    return [(cx + c * x - s * y, cy + s * x + c * y) for x, y in ((-a, -b), (a, -b), (a, b), (-a, b))]


def _caso(rnd):
    """Laje com pilares, vigas e furos, e uma linha que muitas vezes corre sobre uma face ou passa num vértice."""
    casas = rnd.choice((1, 2, 3, 15))
    ar = lambda p: [(round(x, casas), round(y, casas)) for x, y in p]          # noqa: E731
    giro = rnd.choice((0.0, 0.0, 0.0, rnd.uniform(0, math.pi)))
    contorno = ar(_retangulo(rnd, 0.0, 0.0, rnd.uniform(1, 6), rnd.uniform(1, 6), giro))
    if rnd.random() < 0.4:           # em L
        (x0, y0), _, (x1, y1), _ = contorno
        xm, ym = round((x0 + x1) / 2, casas), round((y0 + y1) / 2, casas)
        contorno = [(x0, y0), (x1, y0), (x1, ym), (xm, ym), (xm, y1), (x0, y1)]
    obst = [ar(_retangulo(rnd, rnd.uniform(-6, 6), rnd.uniform(-6, 6), rnd.uniform(0.05, 2), rnd.uniform(0.05, 1),
                          rnd.choice((0.0, giro, rnd.uniform(0, 3))))) for _ in range(rnd.randint(0, 6))]
    if obst and rnd.random() < 0.3:  # obstáculo encostado no bordo
        obst.append([contorno[0], contorno[1], (contorno[1][0], contorno[1][1] + 0.2), (contorno[0][0], contorno[0][1] + 0.2)])
    todos = [contorno, *obst]
    poli = rnd.choice(todos)
    k = rnd.randrange(len(poli))
    p, q = poli[k], poli[(k + 1) % len(poli)]
    tipo = rnd.random()
    if tipo < 0.35:
        p0, d = ((p[0], 0.0), (0.0, 1.0)) if rnd.random() < 0.5 else ((0.0, p[1]), (1.0, 0.0))
    elif tipo < 0.6 and math.dist(p, q) > 1e-6:
        L = math.dist(p, q)
        p0, d = p, ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
    else:
        t = rnd.uniform(0, 2 * math.pi)
        p0, d = (rnd.uniform(-4, 4), rnd.uniform(-4, 4)), (math.cos(t), math.sin(t))
    colados = [o for o in obst if rnd.random() < 0.3]
    return p0, d, contorno, obst, colados


@precisa
def test_dentro_igual_a_referencia(referencia):
    rnd = random.Random(20261224)
    cheios = 0
    for _ in range(12000):
        p0, d, contorno, obst, _c = _caso(rnd)
        for poli in (contorno, *obst):
            borda = rnd.random() < 0.5
            lim = rnd.choice((None, (0.0, rnd.uniform(0.1, 6))))
            r = gr._DENTRO_RS(p0, d, poli, borda, lim)
            assert r is not None
            assert _bits(r) == _bits(referencia(gr._dentro, p0, d, poli, borda=borda, lim=lim))
            assert gr._dentro(p0, d, poli, borda=borda, lim=lim) == r
            cheios += bool(r)
    assert cheios > 5000


@precisa
def test_intervalos_igual_a_referencia(referencia):
    rnd = random.Random(75)
    cheios = varios = 0
    for _ in range(20000):
        p0, d, contorno, obst, colados = _caso(rnd)
        r = gr._INTERVALOS_RS(p0, d, contorno, obst, colados, gr.TRECHO_MINIMO)
        assert r is not None
        assert _bits(r) == _bits(referencia(gr._intervalos, p0, d, (contorno, obst), colados))
        cheios += bool(r)
        varios += len(r) > 1
    assert cheios > 8000 and varios > 2000


@precisa
def test_colado_e_por_identidade_nao_por_valor():
    """Pilar com a face sobre a linha: só o mesmo objeto em `colados` faz a linha parar nele."""
    contorno = [(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)]
    pilar = [(1.0, 1.0), (2.0, 1.0), (2.0, 2.0), (1.0, 2.0)]
    args = (0.0, 1.0), (1.0, 0.0), (contorno, [pilar])
    assert gr._intervalos(*args) == [(0.0, 4.0)] == gr._intervalos(*args, [list(pilar)])
    assert gr._intervalos(*args, [pilar]) == [(0.0, 1.0), (2.0, 4.0)]


@precisa
def test_o_que_nao_e_float_fica_na_referencia():
    poli = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    p0, d = (0.0, 0.5), (1.0, 0.0)
    for x in (np.float64(1.0), 1, math.nan, math.inf):
        torto = [(0.0, 0.0), (x, 0.0), (1.0, 1.0), (0.0, 1.0)]
        assert gr._DENTRO_RS(p0, d, torto, True, None) is None
        assert gr._INTERVALOS_RS(p0, d, poli, [torto], [], 1e-3) is None
    assert gr._INTERVALOS_RS(p0, (0.0, 0.0), poli, [], [], 1e-3) is None
    with pytest.raises(ZeroDivisionError):
        gr._intervalos(p0, (0.0, 0.0), (poli, []))
