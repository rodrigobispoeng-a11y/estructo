"""M5 (revisão do código, 10/12/2026): o ponto da curva Mx-My numa direção sai do Newton em (θ, t) juntos, no lugar
do brentq em θ com brentq em t dentro.

Oráculos: (1) as próprias equações, conferidas por fora com `resultantes` no plano de ruína achado: N = n e o momento
na direção β; (2) a busca em dois níveis de antes (o Newton desligado) acha o mesmo ponto, até o xtol de 1e-12 dos
dois brentq propagado (1e-9 relativo no aproveitamento). Os oráculos à mão do bloco parábola-retângulo continuam em
`test_secao_elu.py` e passam pelo caminho novo.
"""
import math
import random

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.concreto.secao import elu
from estructo.concreto.secao.integracao import resultantes


def _retangulo(b, h, phi, nx, ny, c=0.04, assimetrica=False):
    xs = [-b / 2 + c + i * (b - 2 * c) / (nx - 1) for i in range(nx)]
    ys = [-h / 2 + c + j * (h - 2 * c) / (ny - 1) for j in range(ny)]
    barras = [Barra(x, y, phi if not (assimetrica and y > 0) else 10.0) for x in xs for y in ys
              if x in (xs[0], xs[-1]) or y in (ys[0], ys[-1])]
    return SecaoConcreto.retangular(Concreto(30.0), b, h, barras)


SECOES = [_retangulo(0.20, 0.50, 12.5, 2, 4), _retangulo(0.40, 0.40, 20.0, 3, 3), _retangulo(0.20, 1.20, 10.0, 2, 8),
          _retangulo(0.25, 0.60, 16.0, 3, 5, assimetrica=True)]


def _casos(secao, semente):
    rnd = random.Random(semente)
    n_min, n_max = elu.limites_normal(secao)
    for _ in range(6):
        n = n_min + (n_max - n_min) * rnd.uniform(0.05, 0.95)
        yield n, [(rnd.uniform(-1, 1) * 200, rnd.uniform(-1, 1) * 200) for _ in range(8)]


@pytest.mark.parametrize("k", range(len(SECOES)))
def test_ponto_achado_cumpre_as_equacoes(k):
    secao = SECOES[k]
    for n, momentos in _casos(secao, k):
        for mx, my in momentos:
            beta = elu._direcao(mx, my)
            try:
                th, t = elu._theta_para_direcao(secao, n, beta)
            except elu.ForaDaCurva:
                continue
            r = resultantes(secao, elu.plano_de_ruina(secao, th, t))
            assert r[0] == pytest.approx(n, rel=1e-9, abs=1e-6)
            assert math.remainder(elu._direcao(r[1], r[2]) - beta, 2 * math.pi) == pytest.approx(0.0, abs=1e-9)


@pytest.mark.parametrize("k", range(len(SECOES)))
def test_mesmo_aproveitamento_que_a_busca_em_dois_niveis(k, monkeypatch):
    secao = SECOES[k]
    # G1c: o ELU no núcleo repete este caminho em Python bit a bit (tests/test_elu_rust_g1c.py); aqui se confere a
    # própria referência em Python, com as funções dela trocadas abaixo
    monkeypatch.setattr(elu, "_elu_nucleo", lambda s: None)
    casos = list(_casos(secao, 10 + k))
    novos = [list(elu.aproveitamentos_em_ordem(secao, n, ms)) for n, ms in casos]
    contador = {"ok": 0}
    original = elu._direcao_por_newton

    def contar(*a, **kw):
        r = original(*a, **kw)
        contador["ok"] += r is not None
        return r

    monkeypatch.setattr(elu, "_direcao_por_newton", contar)
    elu.memoria(secao).clear()
    list(elu.aproveitamentos_em_ordem(secao, *casos[0]))
    assert contador["ok"] > 0                       # o caminho novo é o que roda
    monkeypatch.setattr(elu, "_direcao_por_newton", lambda *a, **kw: None)
    elu.memoria(secao).clear()
    antigos = [list(elu.aproveitamentos_em_ordem(secao, n, ms)) for n, ms in casos]
    for a, b in zip(novos, antigos):
        assert a == pytest.approx(b, rel=1e-9)
