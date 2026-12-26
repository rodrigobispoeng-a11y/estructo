"""VE.19 (21/12/2026): `cores_tqs` pelo núcleo compilado (`estructo_nucleo.cores_tqs`) é igual bit a bit à referência
em numpy (o mesmo `cores_tqs` com o núcleo desligado), e as duas iguais a `cor_tqs` valor a valor (o oráculo do VE.1):
barras e lajes, a âncora do zero numa âncora, abaixo da 1ª e acima da última, pontas, ±inf, NaN, ±0, legenda
degenerada, laje escalar ou por valor, `fator` (a hachura escurecida) e `repetir` (as duas pontas da hachura).
Sem o núcleo, pula (com ESTRUCTO_EXIGIR_NUCLEO=1, falha)."""
import math
import os

import numpy as np
import pytest

from estructo.analitico import visualizador_esforcos as ve

rs = ve._nucleo_cores()
if rs is None:
    if os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
        raise AssertionError("núcleo compilado sem cores_tqs")
    pytest.skip("sem o núcleo compilado", allow_module_level=True)


def _referencia(*a, **k):
    """`cores_tqs` com o núcleo desligado (as contas em numpy)."""
    guardado = list(ve._NUCLEO_CORES)
    ve._NUCLEO_CORES[:] = [None]
    try:
        return ve.cores_tqs(*a, **k)
    finally:
        ve._NUCLEO_CORES[:] = guardado


def _bits(m):
    return np.ascontiguousarray(m, dtype=np.float64).view(np.uint64)


def _comparar(vs, lo, hi, laje, fator=None, repetir=1):
    leg = ve.legenda_tqs(lo, hi)
    nucleo = ve.cores_tqs(vs, lo, hi, leg, laje=laje, fator=fator, repetir=repetir)
    ref = _referencia(vs, lo, hi, leg, laje=laje, fator=fator, repetir=repetir)
    assert nucleo.shape == ref.shape == (len(vs) * repetir, 3)
    assert np.array_equal(_bits(nucleo), _bits(ref))
    # oráculo independente do VE.1: `cor_tqs` valor a valor (sem fator nem repetição)
    if fator is None and repetir == 1:
        ljs = np.broadcast_to(np.asarray(laje, dtype=bool), (len(vs),))
        um = [ve.cor_tqs(v, lo, hi, leg, laje=bool(lj)) for v, lj in zip(vs, ljs)]
        assert np.array_equal(_bits(nucleo), _bits(np.array(um, dtype=np.float64).reshape(-1, 3)))


def _valores(lo, hi, rng, n=4000):
    passo = (hi - lo) / ve.N_FAIXAS
    vs = list(rng.uniform(lo - 0.3 * (hi - lo), hi + 0.3 * (hi - lo), n))
    vs += [hi - passo * (k / 8.0 + 0.5) for k in range(-24, 14 * 8 + 24)]
    vs += [0.0, -0.0, lo, hi, math.nan, math.inf, -math.inf, 1e300, -1e300]
    vs += [v + d for v in (0.0, lo, hi) for d in (1e-12, -1e-12, passo / 3, -passo / 3)]
    return vs


@pytest.mark.parametrize("lo, hi", [(-75.0, 65.0), (-1e-3, 100.0), (-100.0, 1e-3), (-125.0, 75.0), (-0.5, 0.5),
                                    (0.0, 40.0), (-40.0, 0.0), (3.0, 9.0), (-7.0, -2.0), (-2.75, 13.4)])
def test_nucleo_igual_a_referencia_e_a_cor_tqs(lo, hi):
    rng = np.random.default_rng(20261221)
    vs = _valores(lo, hi, rng)
    lajes = rng.random(len(vs)) < 0.4
    for laje in (lajes, False, True):
        _comparar(vs, lo, hi, laje)
        _comparar(vs, lo, hi, laje, fator=0.72, repetir=2)
        _comparar(vs, lo, hi, laje, fator=None, repetir=3)
        _comparar(vs, lo, hi, laje, fator=1.0)


@pytest.mark.parametrize("laje", [False, True])
def test_legenda_degenerada_e_vazio(laje):
    """Máximo = mínimo (a cor única, sem o núcleo) e vetor vazio: o mesmo da referência."""
    _comparar([5.0, 5.0, math.nan], 5.0, 5.0, laje, fator=0.72, repetir=2)
    _comparar([], -10.0, 10.0, laje)
    _comparar([], -10.0, 10.0, laje, fator=0.72, repetir=2)


def test_hachura_como_antes_do_ve19():
    """A hachura do visualizador antes do VE.19 (`cores_tqs` → × ESCURECER_HACHURA → `np.repeat(…, 2, axis=0)`)."""
    rng = np.random.default_rng(7)
    vs = rng.uniform(-90.0, 60.0, 5000)
    lajes = rng.random(5000) < 0.5
    leg = ve.legenda_tqs(-90.0, 60.0)
    antes = _referencia(vs, -90.0, 60.0, leg, laje=lajes)
    antes *= 0.72
    antes = np.repeat(antes, 2, axis=0)
    assert np.array_equal(_bits(ve.cores_tqs(vs, -90.0, 60.0, leg, laje=lajes, fator=0.72, repetir=2)), _bits(antes))


@pytest.mark.parametrize("lo, hi", [(-75.0, 65.0), (-0.5, 0.5), (3.0, 9.0)])
def test_contagem_sem_ceil_nas_ancoras(lo, hi):
    """VE.20: o núcleo conta as âncoras sem o `ceil` da biblioteca C (truncado + 1 se ficou abaixo): valores cujo x cai
    exatamente numa âncora inteira e nos vizinhos de 1 ulp para os dois lados, x ínfimo positivo e negativo, x = N."""
    passo = (hi - lo) / ve.N_FAIXAS
    vs = []
    for k in range(-2, ve.N_FAIXAS + 3):
        v = hi - passo * (k + 0.5)
        for _ in range(4):
            vs += [v, np.nextafter(v, math.inf), np.nextafter(v, -math.inf)]
            v = np.nextafter(v, math.inf)
    vs += [hi - passo * 0.5 + d for d in (5e-324, -5e-324, 1e-300, -1e-300)]
    lajes = np.arange(len(vs)) % 2 == 0
    _comparar(vs, lo, hi, lajes)
    _comparar(vs, lo, hi, True, fator=0.72, repetir=2)
