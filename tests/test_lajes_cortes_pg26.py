"""PG.26 (11/12/2026): `laje_desenho._cortes_matriz` na matriz grande testa a reta só nos pares cujas caixas se tocam.
Oráculo: a mesma matriz montada em blocos pequenos (abaixo de `_CORTES_DENSO`, a conta densa de antes), elemento a
elemento igual, com segmentos e caixas sorteados, encostos exatos na borda, segmentos de comprimento nulo e verticais."""
from __future__ import annotations

import numpy as np

from estructo.aplicacoes import laje_desenho as ld


def _densa(segs, caixas, bloco=40):
    out = np.zeros((len(segs), len(caixas)), dtype=bool)
    for i in range(0, len(segs), bloco):
        for j in range(0, len(caixas), bloco):
            sub = ld._cortes_matriz(segs[i:i + bloco], caixas[j:j + bloco])
            assert sub.size <= ld._CORTES_DENSO
            out[i:i + bloco, j:j + bloco] = sub
    return out


def test_esparsa_igual_a_densa():
    rng = np.random.default_rng(26)
    p = rng.uniform(0, 10, (700, 2))
    q = p + rng.normal(0, 1.5, (700, 2))
    q[:50] = p[:50]                                    # comprimento nulo (o ponto)
    q[50:100, 0] = p[50:100, 0]                        # verticais
    segs = np.hstack([p, q])
    c0 = rng.uniform(0, 10, (300, 2))
    caixas = np.hstack([c0, c0 + rng.uniform(0.1, 1.0, (300, 2))])
    caixas[:20, 0] = segs[:20, 0]                      # borda exatamente sobre o ponto
    grande = ld._cortes_matriz(segs, caixas)
    assert grande.size > ld._CORTES_DENSO
    assert 0 < grande.sum() < grande.size
    assert np.array_equal(grande, _densa(segs, caixas))


def test_vazios():
    assert ld._cortes_matriz(np.zeros((0, 4)), np.ones((5000, 4))).shape == (0, 5000)
