"""PG.79: cada carga contra todas as barras de viga (`cargas._vigas_sob_o_ponto` e o laço de `_partes_da_linha`) no núcleo
compilado dá, bit a bit, a resposta da referência em Python; e a geometria guardada não muda a repartição.

Oráculo: as próprias funções em Python (com o núcleo desligado no módulo), em casos sorteados com semente fixa: ponto
sobre a barra, na ponta, no limite da meia largura, barra de comprimento nulo, barra inclinada."""
import math
import os
import random
from types import SimpleNamespace as NS

import numpy as np
import pytest

from estructo.analitico import cargas as cg
from estructo.geometria import nucleo
from estructo.geometria import poligonos as pg

if nucleo.modulo() is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
precisa = pytest.mark.skipif(cg._VIGAS_RS is None, reason="estructo_nucleo (Rust) não compilado neste ambiente")


def _geometria(barras, offsets=()):
    """barras: [(ponta, ponta)] em 3D; offsets: {barra: vetor na ponta i}."""
    offsets = dict(offsets)
    nos, bs = [], []
    for k, (a, c) in enumerate(barras):
        nos += [NS(id=f"{k}i", x=a[0], y=a[1], z=a[2]), NS(id=f"{k}j", x=c[0], y=c[1], z=c[2])]
        bs.append(NS(id=f"B{k}", tipo="grelha", no_i=f"{k}i", no_j=f"{k}j", offset_i=f"o{k}", offset_j=""))
    return cg._Geometria(NS(nos=nos, barras=bs, offsets=[NS(id=f"o{k}", vetor=v) for k, v in offsets.items()]))


def _planta(rnd):
    barras, offsets, vigas = [], {}, {}
    for k in range(rnd.randint(1, 40)):
        a = (rnd.uniform(0, 12), rnd.uniform(0, 12), rnd.choice([0.0, 3.0]))
        if rnd.random() < 0.6:                                      # nos eixos, coordenadas redondas
            a = (round(a[0], 1), round(a[1], 1), a[2])
            v = rnd.choice([(0.35, 0.0), (0.0, 0.35), (-1.0, 0.0), (0.0, 0.0)])
        else:
            v = (rnd.uniform(-1, 1), rnd.uniform(-1, 1))
        c = (a[0] + v[0], a[1] + v[1], a[2] + rnd.choice([0.0, 0.0, 0.2]))
        barras.append((a, c))
        if rnd.random() < 0.2:
            offsets[k] = (0.05, -0.1, 0.0)
        vigas[f"B{k}"] = rnd.choice([0.07, 0.10, 0.4, rnd.uniform(0.05, 1.5)])
    return _geometria(barras, offsets), vigas


def _pontos(rnd, geo, vigas):
    for _ in range(12):
        yield (rnd.uniform(-1, 13), rnd.uniform(-1, 13))
        bid = rnd.choice(list(vigas))
        a, c, _l = geo.trecho(bid)
        t = rnd.choice([0.0, 0.5, 1.0, rnd.random()])
        p = (a[0] + t * (c[0] - a[0]), a[1] + t * (c[1] - a[1]))
        yield p
        yield (p[0], p[1] + vigas[bid] + rnd.choice([0.0, pg.TOL, 2 * pg.TOL]))


@precisa
def test_projecoes_e_perto_iguais_bit_a_bit():
    rnd = random.Random(79)
    achados = 0
    for _ in range(150):
        geo, vigas = _planta(rnd)
        rs = geo.vigas_no_nucleo(vigas)
        assert rs is not None and geo.vigas_no_nucleo(dict(vigas)) is rs             # guardado
        ids = list(vigas)
        for q in _pontos(rnd, geo, vigas):
            ref = cg._vigas_sob_o_ponto(geo, vigas, q)
            assert repr(cg._vigas_sob_o_ponto(geo, vigas, q, rs)) == repr(ref)
            assert [ids[i] for i in rs.perto(q)] == [
                b for b in ids if pg.distancia_ponto_segmento(q, geo.trecho(b)[0][:2], geo.trecho(b)[1][:2]) <= vigas[b] + pg.TOL]
            achados += len(ref)
    assert achados > 1000


@precisa
def test_partes_da_linha_iguais_com_e_sem_o_nucleo():
    rnd = random.Random(80)
    for n in range(40):
        geo, vigas = _planta(rnd)
        laje = {b: vigas.pop(b) for b in list(vigas)[::2]}
        barras = [geo.barras[b] for b in laje]
        pontos = [(rnd.uniform(0, 12), rnd.uniform(0, 12)) for _ in range(rnd.randint(2, 4))]
        args = (barras, vigas, pontos, "L1", "L1", n % 3 == 0)
        sem = NS(nos=geo.nos, offsets=geo.offsets, barras=geo.barras, trecho=geo.trecho, ordem=geo.ordem)   # a referência
        # duas vezes com a mesma geometria: a 2ª usa as listas guardadas
        assert repr(cg._partes_da_linha(geo, *args)) == repr(cg._partes_da_linha(sem, *args)) == repr(cg._partes_da_linha(geo, *args))


@precisa
def test_numero_que_nao_e_float_do_python_fica_na_referencia():
    geo, vigas = _planta(random.Random(1))
    assert _geometria([((0, 0, 0), (1, 0, 0))]).vigas_no_nucleo({"B0": 0.1}) is not None       # o offset 0,0 já faz float
    assert geo.vigas_no_nucleo({"B0": np.float64(0.1)}) is None
    assert geo.vigas_no_nucleo({"B0": math.inf}) is None
    rs = geo.vigas_no_nucleo(vigas)
    for q in ((1, 2.0), (np.float64(1.0), 2.0), (math.nan, 0.0), (0.0, 0.0, 0.0), [0.0, 0.0]):
        assert rs.projecoes(q) is None and rs.perto(q) is None


def test_geometria_guardada_da_o_mesmo_trecho_e_a_mesma_ordem():
    geo = _geometria([((0.0, 0.0, 3.0), (4.0, 0.0, 3.0)), ((1.0, 1.0, 3.0), (1.0, 1.0, 3.0))], {0: (0.5, 0.0, 0.0)})
    assert geo.trecho("B0") == ((0.5, 0.0, 3.0), (4.0, 0.0, 3.0), 3.5) and geo.trecho("B0") is geo.trecho("B0")
    assert geo.ordem("B0") == (((0.5, 0.0, 3.0), (4.0, 0.0, 3.0)), "grelha", "B0")
    # à mão: o ponto (2; 0,1) fica a 0,1 do eixo da B0, a 1,5 m do começo do trecho deformável
    (d, bid, t, p3), = cg._vigas_sob_o_ponto(geo, {"B0": 0.1, "B1": 0.1}, (2.0, 0.1), geo.vigas_no_nucleo({"B0": 0.1, "B1": 0.1}))
    assert (d, bid, t, p3) == (0.1, "B0", 1.5, (2.0, 0.0, 3.0))
