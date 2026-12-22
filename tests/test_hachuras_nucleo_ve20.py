"""VE.20 (21/12/2026): os pontos e os valores das hachuras pelo núcleo compilado (`estructo_nucleo.hachuras`) são
iguais bit a bit às contas em numpy de antes (oráculo escrito aqui, operação por operação: dois `take`, d1 − d0, × f,
+ d0, gravado em float32 na linha ímpar do molde; o mesmo para os valores), com valores grandes (estouro do float32),
NaN, ±inf, ±0, f nas pontas (0 e 1) e barras de um ponto (k0 = k1); e os atores do visualizador numa grelha real saem
iguais com e sem o núcleo. Sem o núcleo, pula (com ESTRUCTO_EXIGIR_NUCLEO=1, falha)."""
import math
import os

import numpy as np
import pytest

from estructo_ui.janelas import visualizador_esforcos as vz

rs = vz._nucleo_hachuras()
if rs is None:
    if os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
        raise AssertionError("núcleo compilado sem hachuras")
    pytest.skip("sem o núcleo compilado", allow_module_level=True)


def _numpy(desenho, vals, k0, k1, f, molde):
    """As contas de antes do VE.20 (`atores_diagramas`), na mesma ordem."""
    d0 = np.take(desenho, k0, axis=0)
    h_topo = np.take(desenho, k1, axis=0)
    h_topo -= d0
    h_topo *= f[:, None]
    h_topo += d0
    v0 = vals.take(k0)
    h_val = vals.take(k1)
    h_val -= v0
    h_val *= f
    h_val += v0
    h_xyz = molde.copy()
    h_xyz[1::2] = h_topo
    return h_xyz, h_val


def _nucleo(desenho, vals, k0, k1, f, molde):
    xyz = np.empty_like(molde)
    val = np.empty(len(f), dtype=np.float64)
    rs(desenho, vals, k0, k1, f, molde, xyz, val)
    return xyz, val


def _igual(a, b):
    assert a.dtype == b.dtype and a.shape == b.shape
    largura = {1: np.uint8, 4: np.uint32, 8: np.uint64}[a.dtype.itemsize]   # VE.21: cores em bytes
    assert np.array_equal(a.view(largura), b.view(largura))


@pytest.mark.parametrize("semente", range(6))
def test_nucleo_igual_as_contas_em_numpy(semente):
    rng = np.random.default_rng(semente)
    n, h = 500, 3000
    escala = [1.0, 1e-30, 1e3, 1e39, 1e300, 37.25][semente]
    desenho = rng.normal(size=(n, 3)) * escala
    vals = rng.normal(size=n) * escala
    desenho[:5] = [[math.nan, 0.0, -0.0], [math.inf, -math.inf, 1.0], [-0.0, -0.0, -0.0], [3e38, -3.4e38, 1e-45],
                   [0.1, 0.2, 0.3]]
    vals[:5] = [math.nan, math.inf, -0.0, 3.5e38, 0.1]
    k0 = rng.integers(0, n, h).astype(np.int64)
    k1 = np.where(rng.random(h) < 0.1, k0, rng.integers(0, n, h)).astype(np.int64)
    f = rng.random(h)
    f[:20] = [0.0, 1.0, 0.5, 0.25, 1 / 3] * 4
    molde = rng.normal(size=(2 * h, 3)).astype(np.float32)
    molde[1::2] = 0.0
    a, b = _numpy(desenho, vals, k0, k1, f, molde), _nucleo(desenho, vals, k0, k1, f, molde)
    _igual(a[0], b[0])
    _igual(a[1], b[1])


def test_vazio_e_erros():
    vazio = np.zeros((0, 3))
    a = _nucleo(np.zeros((2, 3)), np.zeros(2), np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0),
                np.zeros((0, 3), np.float32))
    assert a[0].shape == (0, 3) and a[1].shape == (0,)
    with pytest.raises(ValueError):                         # índice fora do vetor
        _nucleo(vazio + np.zeros((1, 3)), np.zeros(1), np.array([1]), np.array([0]), np.zeros(1),
                np.zeros((2, 3), np.float32))
    with pytest.raises(ValueError):                         # tamanhos
        _nucleo(np.zeros((1, 3)), np.zeros(2), np.array([0]), np.array([0]), np.zeros(1), np.zeros((2, 3), np.float32))


def test_atores_iguais_com_e_sem_o_nucleo():
    """Uma grelha real (o caso do VE.18): a hachura (pontos e cores) e os demais atores iguais com e sem o núcleo."""
    from test_ve18_troca_combinacao import _arr, _poly, grelha as _grelha

    from estructo.analitico import visualizador_esforcos as ve
    snap, res, combs, _av = _grelha.__wrapped__()
    av = ve.avaliador(snap, res)
    for grandeza in ("My", "Vz"):
        cena = ve.cena(snap, res, combs[0], grandeza, divisoes=5, avaliador=av)
        com = vz.atores_diagramas(cena, 0.7)
        guardado = list(vz._NUCLEO_HACHURAS)
        vz._NUCLEO_HACHURAS[:] = [None]
        try:
            sem = vz.atores_diagramas(cena, 0.7)
        finally:
            vz._NUCLEO_HACHURAS[:] = guardado
        for nome in ("hachura", "cheio"):
            pa, pb = _poly(com, nome), _poly(sem, nome)
            _igual(_arr(pa.GetPoints().GetData()), _arr(pb.GetPoints().GetData()))
            _igual(_arr(pa.GetPointData().GetScalars()), _arr(pb.GetPointData().GetScalars()))
        assert _poly(com, "hachura").GetNumberOfPoints() > 0
