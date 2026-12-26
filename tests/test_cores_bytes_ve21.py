"""VE.21 (22/12/2026): as cores do visualizador de esforços entregues ao VTK já em bytes (uint8). Oráculo: a conversão
do próprio VTK (`SetColorModeToDirectScalars` com cores em float64, `vtkScalarsToColors::ColorToUChar(double)`), que
é o que a placa recebia antes. As cores em bytes (`cores_tqs(..., em_bytes=True)`, com e sem o núcleo compilado, e
`bytes_do_vtk`) dão à placa os mesmos bytes que as cores em float davam, e os atores dos diagramas também."""
import math

import numpy as np
import pytest

from estructo.analitico import visualizador_esforcos as ve
from estructo_ui.janelas import visualizador_esforcos as vz
from test_cores_tqs_nucleo_ve19 import _valores
from test_ve18_troca_combinacao import _na_placa, _poly, grelha  # noqa: F401  (fixture)


def _sem_nucleo(*a, **k):
    guardado = list(ve._NUCLEO_CORES)
    ve._NUCLEO_CORES[:] = [None]
    try:
        return ve.cores_tqs(*a, **k)
    finally:
        ve._NUCLEO_CORES[:] = guardado


def test_bytes_do_vtk_igual_a_conversao_do_vtk():
    """Uma grade fina de [0, 1] (com os empates (k + 0,5)/255 e os vizinhos em ulp de k/255): os bytes de
    `bytes_do_vtk` são os do VTK, canal a canal (o alfa do VTK é 255)."""
    k = np.arange(256, dtype=np.float64)
    ts = np.concatenate([np.linspace(0.0, 1.0, 300_001), k / 255.0, (k[:-1] + 0.5) / 255.0,
                         np.nextafter(k / 255.0, -1.0)[1:], np.nextafter(k / 255.0, 2.0)[:-1],
                         np.nextafter((k[:-1] + 0.5) / 255.0, -1.0), np.nextafter((k[:-1] + 0.5) / 255.0, 2.0),
                         [0.0, 1.0, math.nextafter(1.0, 0.0), 5e-324]])
    ts = ts[: len(ts) // 3 * 3].reshape(-1, 3)
    placa = _na_placa(ts)
    assert placa.shape == (len(ts), 4) and (placa[:, 3] == 255).all()
    b = ve.bytes_do_vtk(ts)
    assert b.dtype == np.uint8
    assert np.array_equal(placa[:, :3], b)
    assert np.array_equal(_na_placa(b), placa)          # e o VTK usa os bytes como estão


@pytest.mark.parametrize("lo, hi", [(-75.0, 65.0), (-1e-3, 100.0), (0.0, 40.0), (-7.0, -2.0), (-0.5, 0.5),
                                    (5.0, 5.0)])
def test_cores_em_bytes_iguais_na_placa(lo, hi):
    rng = np.random.default_rng(20261222)
    vs = _valores(lo, hi, rng, n=3000) if hi > lo else [5.0, 5.0, math.nan]
    leg = ve.legenda_tqs(lo, hi)
    lajes = rng.random(len(vs)) < 0.4
    for laje in (lajes, False, True):
        for fator, repetir in ((None, 1), (vz.ESCURECER_HACHURA, 2)):
            cores = ve.cores_tqs(vs, lo, hi, leg, laje=laje, fator=fator, repetir=repetir)
            assert cores.dtype == np.float64 and (cores >= 0.0).all() and (cores <= 1.0).all()
            placa = _na_placa(cores)
            for f in (ve.cores_tqs, _sem_nucleo):
                b = f(vs, lo, hi, leg, laje=laje, fator=fator, repetir=repetir, em_bytes=True)
                assert b.dtype == np.uint8 and b.shape == cores.shape
                assert np.array_equal(b, placa[:, :3])
                assert np.array_equal(_na_placa(b), placa)


def test_nucleo_antigo_so_float():
    """Núcleo sem a saída em bytes (anterior ao VE.21): a conta em float64 pelo núcleo e os bytes em numpy."""
    rs = ve._nucleo_cores()
    if rs is None:
        pytest.skip("sem o núcleo compilado")

    def antigo(*a):
        if a[-1].dtype != np.float64:
            raise BufferError("esperado float64")
        return rs(*a)
    guardado = list(ve._NUCLEO_CORES)
    ve._NUCLEO_CORES[:] = [antigo]
    try:
        vs = list(np.linspace(-80.0, 70.0, 997)) + [math.nan]
        b = ve.cores_tqs(vs, -75.0, 65.0, laje=True, fator=0.72, repetir=2, em_bytes=True)
    finally:
        ve._NUCLEO_CORES[:] = guardado
    assert np.array_equal(b, ve.bytes_do_vtk(ve.cores_tqs(vs, -75.0, 65.0, laje=True, fator=0.72, repetir=2)))


@pytest.mark.parametrize("grandeza", ["My", "Vz", "D"])
def test_atores_com_os_mesmos_bytes_na_placa(grelha, grandeza):  # noqa: F811
    """Os atores dos diagramas (faixas cheias, linha, eixos e hachuras) com as cores em bytes dão à placa os mesmos
    bytes que com as cores em float64 (o caminho de antes, `em_bytes` desligado)."""
    snap, res, combs, _av = grelha
    cena = ve.cena(snap, res, combs[0], grandeza, divisoes=5, avaliador=ve.avaliador(snap, res))
    agora = vz.atores_diagramas(cena, 0.7)
    original = ve.cores_tqs

    def em_float(*a, em_bytes=False, **k):
        return original(*a, **k)
    ve.cores_tqs = em_float
    try:
        antes = vz.atores_diagramas(cena, 0.7)
    finally:
        ve.cores_tqs = original
    assert set(agora) == set(antes)
    nomes = [k for k in ("cheio", "linha", "eixo", "eixo_laje", "hachura") if k in agora]
    assert ("linha" in nomes) if grandeza == "D" else {"cheio", "hachura"} <= set(nomes)   # D: só a deformada
    for nome in nomes:
        a, b = _poly(agora, nome).GetPointData().GetScalars(), _poly(antes, nome).GetPointData().GetScalars()
        assert a.GetDataTypeAsString() == "unsigned char" and b.GetDataTypeAsString() == "double"
        assert np.array_equal(_na_placa(a), _na_placa(b))
