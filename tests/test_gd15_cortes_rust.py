"""GD.15 (14/12/2026): `laje_desenho._cortes_matriz` pelo núcleo compilado é igual à referência em numpy
(`_cortes_matriz_py`), nos ramos denso e esparso, com contatos exatos na borda, segmentos de comprimento nulo e
arrays vazios. Sem o núcleo, pula (com ESTRUCTO_EXIGIR_NUCLEO=1, falha)."""
import os

import numpy as np
import pytest

from estructo.aplicacoes import laje_desenho as ld

rs = ld._nucleo_cortes()
if rs is None:
    if os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
        raise AssertionError("núcleo compilado sem cortes_matriz")
    pytest.skip("sem o núcleo compilado", allow_module_level=True)


def _comparar(segs, caixas):
    ref = ld._cortes_matriz_py(segs, caixas)
    nucleo = ld._cortes_matriz(segs, caixas)
    assert nucleo.shape == ref.shape and nucleo.dtype == ref.dtype
    assert np.array_equal(nucleo, ref)


def test_aleatorios_densos_e_esparsos():
    rng = np.random.default_rng(20261214)
    for n, m in [(1, 1), (3, 7), (20, 30), (64, 64), (65, 64), (200, 150), (5, 1000)]:
        for escala in (1e-3, 1.0, 37.5):
            segs = rng.uniform(-1, 1, (n, 4)) * escala
            a = rng.uniform(-1, 1, (m, 2)) * escala
            b = a + rng.uniform(0, 0.3, (m, 2)) * escala
            _comparar(segs, np.hstack([a, b]))


def test_bordas_pontos_e_vazios():
    # grade: segmentos horizontais, verticais e pontos exatamente sobre as bordas das caixas
    v = np.array([0.0, 0.25, 0.5, 1.0, 1.5])
    segs = np.array([[x0, y, x1, y] for x0 in v for x1 in v for y in v]
                    + [[x, y0, x, y1] for x in v for y0 in v for y1 in v]
                    + [[x, y, x, y] for x in v for y in v]
                    + [[0.0, 0.0, 1.0, 1.0], [-1.0, 1.0, 1.0, -1.0], [0.5, -0.0, 0.5, 0.0]])
    caixas = np.array([[0.0, 0.0, 0.5, 0.5], [0.5, 0.5, 1.0, 1.0], [0.25, 0.25, 0.25, 0.25], [-0.0, -0.0, 0.0, 0.0]])
    _comparar(segs, caixas)
    _comparar(np.zeros((0, 4)), caixas)
    _comparar(segs, np.zeros((0, 4)))


def test_vistas_nao_contiguas():
    rng = np.random.default_rng(7)
    grande = rng.uniform(0, 10, (40, 8))
    segs, caixas = grande[:, ::2], np.sort(rng.uniform(0, 10, (30, 4)).reshape(30, 2, 2), axis=1).reshape(30, 4)
    _comparar(segs, caixas[:, [0, 2, 1, 3]])
