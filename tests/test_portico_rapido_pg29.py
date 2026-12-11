"""PG.29 (11/12/2026): na linha da grelha (`grelha._intervalos`), o obstáculo com todos os vértices do mesmo lado da
reta (com folga) sai sem a conta do `_dentro`. Oráculo: a mesma função sem o atalho, comparada bit a bit em retas e
obstáculos sorteados, inclusive retas sobre faces e vértices (colados, rasantes)."""
from __future__ import annotations

import random

import pytest

from estructo.analitico import grelha as gr


def _retangulo(x, y, a, b):
    return [(x, y), (x + a, y), (x + a, y + b), (x, y + b)]


@pytest.mark.parametrize("semente", range(20))
def test_intervalos_iguais_sem_o_atalho(semente, monkeypatch):
    rng = random.Random(semente)
    contorno = _retangulo(0.0, 0.0, 10.0, 8.0)
    obst = []
    for _ in range(rng.randint(1, 25)):
        x, y = round(rng.uniform(-1.0, 10.0), 2), round(rng.uniform(-1.0, 8.0), 2)
        if rng.random() < 0.3:      # polígono qualquer (pilar girado)
            obst.append([(x, y), (x + rng.uniform(0.1, 1.0), y + rng.uniform(-0.3, 0.3)),
                         (x + rng.uniform(0.2, 1.0), y + rng.uniform(0.2, 1.0))])
        else:
            obst.append(_retangulo(x, y, round(rng.uniform(0.12, 1.0), 2), round(rng.uniform(0.12, 1.0), 2)))
    xs = sorted({q[0] for p in obst for q in p} | {round(rng.uniform(0.0, 10.0), 2) for _ in range(15)})
    ys = sorted({q[1] for p in obst for q in p} | {round(rng.uniform(0.0, 8.0), 2) for _ in range(15)})
    retas = [gr._reta("y", x + dx) for x in xs for dx in (0.0, 5e-7, -2e-6)]
    retas += [gr._reta("x", y + dy) for y in ys for dy in (0.0, 5e-7, -2e-6)]
    colados = tuple(obst[::3])
    rapido = [gr._intervalos(p0, d, (contorno, obst), colados) for p0, d in retas]
    monkeypatch.setattr(gr, "_longe_da_reta", lambda *_a: False)
    antes = [gr._intervalos(p0, d, (contorno, obst), colados) for p0, d in retas]
    assert rapido == antes


def test_longe_da_reta():
    p0, d = gr._reta("y", 1.0)                     # x = 1
    assert gr._longe_da_reta(p0, d, _retangulo(2.0, 0.0, 1.0, 1.0))
    assert gr._longe_da_reta(p0, d, _retangulo(-1.0, 0.0, 1.0 - 1e-5, 1.0))
    assert not gr._longe_da_reta(p0, d, _retangulo(1.0, 0.0, 1.0, 1.0))           # face sobre a reta
    assert not gr._longe_da_reta(p0, d, _retangulo(1.0 + 1e-7, 0.0, 1.0, 1.0))    # dentro da folga
    assert not gr._longe_da_reta(p0, d, _retangulo(0.5, 0.0, 1.0, 1.0))           # cortado
