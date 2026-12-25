"""PG.83: quantas linhas e textos o texto de uma chamada toca (`chamadas_tipicos.afastar`), no núcleo compilado, igual à
conta da referência em Python (o oráculo), em casos sorteados com semente fixa; e o detalhe inteiro sai igual."""
import math
import os
import random
import re

import numpy as np
import pytest

from estructo.desenho import chamadas_tipicos as ch
from estructo.desenho import tipico_furo_viga as tf
from estructo.geometria import nucleo

if nucleo.modulo() is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
precisa = pytest.mark.skipif(ch._OBSTACULOS_RS is None, reason="estructo_nucleo (Rust) não compilado neste ambiente")


def _ret(rnd):
    x, y, b, h = rnd.randint(0, 20) / 2, rnd.randint(0, 20) / 2, rnd.choice([0.0, 1.0, 2.5]), rnd.choice([0.5, 1.0])
    a = rnd.choice([0.0, 0.0, math.pi / 2, rnd.uniform(0, 3)])
    c, s = math.cos(a), math.sin(a)
    r = [(x + c * u - s * v, y + s * u + c * v) for u, v in ((0.0, 0.0), (b, 0.0), (b, h), (0.0, h))]
    return r[::-1] if rnd.random() < 0.3 else r


def _referencia(textos, segs, rets):
    n = 0
    for r in textos:
        x0, x1, y0, y1 = min(p[0] for p in r), max(p[0] for p in r), min(p[1] for p in r), max(p[1] for p in r)
        n += sum(1 for a, b in segs if not (max(a[0], b[0]) < x0 or min(a[0], b[0]) > x1 or max(a[1], b[1]) < y0 or min(a[1], b[1]) > y1)
                 and ch._ret_x_seg(r, a, b))
        n += sum(1 for o in rets if ch._ret_x_ret(r, o))
    return n


@precisa
def test_contagem_igual():
    rnd = random.Random(83)
    total = 0
    for _ in range(600):
        segs = [((rnd.randint(0, 20) / 2, rnd.uniform(0, 10)), (rnd.randint(0, 20) / 2, rnd.randint(0, 20) / 2)) for _ in range(12)]
        rets, textos = [_ret(rnd) for _ in range(6)], [_ret(rnd) for _ in range(2)]
        for so_segs, so_rets in ((segs, []), ([], rets), (segs, rets)):
            esperado = _referencia(textos, so_segs, so_rets)
            assert ch._OBSTACULOS_RS(so_segs, so_rets).tocados(textos) == esperado
        total += esperado
    assert total > 500


@precisa
def test_numero_que_nao_e_float_fica_na_referencia():
    r = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    assert ch._OBSTACULOS_RS([((0, 0.0), (1.0, 1.0))], []) is None
    assert ch._OBSTACULOS_RS([((0.0, 0.0, 0.0), (1.0, 1.0, 0.0))], []) is None
    assert ch._OBSTACULOS_RS([], [r[:3]]) is None
    ob = ch._OBSTACULOS_RS([((0.5, -1.0), (0.5, 2.0))], [])
    assert ob.tocados([r]) == 1 and ob.tocados([[(np.float64(0.0), 0.0), *r[1:]]]) is None


def _sem_ids(det):
    return re.sub(r"id='[0-9a-f-]+'", "id", str(det))


@precisa
@pytest.mark.parametrize("variante", tf.VARIANTES, ids=["circular", "retangular"])
def test_detalhe_do_furo_igual_com_e_sem_o_nucleo(variante, monkeypatch):
    com = _sem_ids(tf.detalhe(variante))
    monkeypatch.setattr(ch, "_OBSTACULOS_RS", None)
    assert com == _sem_ids(tf.detalhe(variante))
