"""PG.82: a área de cada vazio da nervurada coberta pela faixa de cada barra e o trecho do corte da RPU na faixa da barra,
no núcleo compilado, iguais bit a bit à referência em Python (o oráculo), em casos sorteados com semente fixa e à mão."""
import math
import os
import random
from types import SimpleNamespace as NS

import numpy as np
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico.solver import snapshot as ss
from estructo.geometria import nucleo
from estructo.geometria import poligonos as pg
from estructo.lajes import esforcos_rpu as er

if nucleo.modulo() is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
precisa = pytest.mark.skipif(cg._FAIXAS_RS is None, reason="estructo_nucleo (Rust) não compilado neste ambiente")


def _trecho(rnd):
    a = (rnd.uniform(0, 3), rnd.uniform(0, 3), 3.0)
    v = rnd.choice([(0.6, 0.0), (0.0, 0.6), (-0.6, 0.0), (0.0, 0.0), (rnd.uniform(-1, 1), rnd.uniform(-1, 1))])
    if rnd.random() < 0.6:
        a = (round(a[0] / 0.6) * 0.6, round(a[1] / 0.6) * 0.6, 3.0)
    c = (a[0] + v[0], a[1] + v[1], 3.0)
    return (a, c, math.dist(a, c)), rnd.choice([0.3, 0.15, rnd.uniform(0.01, 0.5)])


def _referencia(base, trecho, w):
    """O corpo do laço de `_sem_o_peso_dos_vazios`, com `cargas._recortar`."""
    pa, pb, comp = trecho
    xs, ys = [q[0] for q in base], [q[1] for q in base]
    if comp <= 0.0 or max(xs) <= min(pa[0], pb[0]) - w or min(xs) >= max(pa[0], pb[0]) + w or \
            max(ys) <= min(pa[1], pb[1]) - w or min(ys) >= max(pa[1], pb[1]) + w:
        return None
    tx, ty = (pb[0] - pa[0]) / comp, (pb[1] - pa[1]) / comp
    local = [((q[0] - pa[0]) * tx + (q[1] - pa[1]) * ty, -(q[0] - pa[0]) * ty + (q[1] - pa[1]) * tx) for q in base]
    r = cg._recortar(local, 0.0, -w, comp, w)
    area = abs(pg.area_assinada(r)) if len(r) >= 3 else 0.0
    return area if area > 1e-9 else None


@precisa
def test_areas_cobertas_iguais_bit_a_bit():
    rnd = random.Random(82)
    achadas = 0
    for _ in range(300):
        trechos = [_trecho(rnd) for _ in range(30)]
        rs = cg._FAIXAS_RS(trechos)
        x, y, l1, l2 = rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.choice([0.5, rnd.uniform(0.1, 1.5)]), 0.5
        if rnd.random() < 0.6:
            x, y = round(x / 0.6) * 0.6 + 0.05, round(y / 0.6) * 0.6 + 0.05
        base = [(x, y), (x + l1, y), (x + l1, y + l2), (x, y + l2)]
        if rnd.random() < 0.3:
            base = tuple(reversed(base))
        quais = sorted(rnd.sample(range(30), 20))
        esperado = [(k, v) for k in quais if (v := _referencia(base, *trechos[k])) is not None]
        assert repr(rs.cobertas(base, quais)) == repr(esperado)
        achadas += len(esperado)
    assert achadas > 300


@precisa
@pytest.mark.parametrize("angulo", [0.0, 90.0])
def test_nervurada_inteira_igual_com_e_sem_o_nucleo(angulo, monkeypatch):
    """A função de verdade, `_sem_o_peso_dos_vazios`, dentro do carregamento da grelha."""
    from estructo.analitico import grelha
    from tests.test_grelha_nervurada import _caso
    proj, ed, cob, _laje = _caso(angulo)
    g = grelha.gerar(proj, ed, cob.id)
    assert not g.erros
    usadas = []
    monkeypatch.setattr(cg, "_FAIXAS_RS", lambda t, rs=cg._FAIXAS_RS: usadas.append(t) or rs(t))
    com = cg.carregar_grelha(proj, ed, g, cob.id)
    assert usadas and com.cargas
    monkeypatch.setattr(cg, "_FAIXAS_RS", None)
    assert repr(com) == repr(cg.carregar_grelha(proj, ed, g, cob.id))


@precisa
def test_area_coberta_a_mao_e_numeros_fora_do_padrao():
    # barra de 1 m em x, meia largura 0,3; vazio 0,5 × 0,5 que começa em (0,8; 0,1): cobre 0,2 × 0,2
    rs = cg._FAIXAS_RS([(((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), 1.0), 0.3)])
    base = [(0.8, 0.1), (1.3, 0.1), (1.3, 0.6), (0.8, 0.6)]
    (k, area), = rs.cobertas(base, [0])
    assert k == 0 and area == pytest.approx(0.04, abs=1e-15)
    assert rs.cobertas([(np.float64(0.8), 0.1), *base[1:]], [0]) is None and rs.cobertas([], [0]) is None
    assert cg._FAIXAS_RS([(((0, 0.0, 0.0), (1.0, 0.0, 0.0), 1.0), 0.3)]) is None


@precisa
def test_intervalo_na_faixa_igual_bit_a_bit(monkeypatch):
    rnd = random.Random(83)
    casos = []
    for _ in range(4000):
        (a, c, comp), w = _trecho(rnd)
        if comp == 0.0:
            continue
        ang = rnd.choice([0.0, math.pi / 2, rnd.uniform(0, math.pi)])
        o = rnd.choice([(rnd.uniform(0, 3), rnd.uniform(0, 3)), a[:2], (a[0], a[1] + w)])
        casos.append((o, (math.cos(ang), math.sin(ang)), er.CampoBarra(a[:2], c[:2], 2 * w, [0.0], [[0.0]])))
    com = [er._intervalo_na_faixa(*x) for x in casos]
    monkeypatch.setattr(er, "_FAIXA_RS", None)
    assert repr(com) == repr([er._intervalo_na_faixa(*x) for x in casos])
    assert 300 < sum(r is not None for r in com) < len(casos) - 500


def test_ordem_geometrica_das_barras():
    """A chave: as pontas (com o offset) arredondadas a 1e-6, a menor primeiro, e o id."""
    pontos, indice = [(1.0, 0.0, 3.0), (0.0, 0.00000049, 3.0)], {"a": 0, "b": 1}
    b = NS(id="B", no_i="a", no_j="b", offset_i="o", offset_j="")
    esperado = (((0.0, 0.0, 3.0), (1.1, 0.0, 3.0)), "B")
    assert ss._ordem_geometrica(b, pontos, indice, {"o": (0.1, 0.0, 0.0)}) == esperado
    b = NS(id="B", no_i="b", no_j="a", offset_i="", offset_j="o")
    assert ss._ordem_geometrica(b, pontos, indice, {"o": (0.1, 0.0, 0.0)}) == esperado
