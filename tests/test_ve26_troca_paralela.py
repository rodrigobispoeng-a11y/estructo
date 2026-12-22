"""VE.26 (22/12/2026): a troca de combinação repartida entre os núcleos do processador. Igual bit a bit às contas em numpy
de antes (oráculos escritos aqui): `pontos_diagrama` (base + (valor·escala)·direção e a linha do diagrama no molde),
`extremos_barras` (o primeiro maior e o primeiro menor de cada barra, contra `max`/`min` do Python), as hachuras e as
cores em quantidade que reparte as contas entre linhas, e os rótulos num `%` só contra `_fmt` valor a valor. Sem o
núcleo, só os rótulos (com ESTRUCTO_EXIGIR_NUCLEO=1, falha)."""
import math
import os

import numpy as np
import pytest

from estructo.analitico import visualizador_esforcos as ve
from estructo_ui.janelas import visualizador_esforcos as vz

PONTOS, EXTREMOS = vz._nucleo_ve26()
_sem = PONTOS is None or EXTREMOS is None
if _sem and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise AssertionError("núcleo compilado sem pontos_diagrama ou extremos_barras")
_precisa = pytest.mark.skipif(_sem, reason="sem o núcleo compilado")


def _bits(a, b):
    assert a.dtype == b.dtype and a.shape == b.shape
    t = {1: np.uint8, 4: np.uint32, 8: np.uint64}[a.dtype.itemsize]
    nan = np.isnan(a) if a.dtype.kind == "f" else np.zeros(a.shape, dtype=bool)
    assert np.array_equal(nan, np.isnan(b) if b.dtype.kind == "f" else nan)
    assert np.array_equal(a.view(t)[~nan], b.view(t)[~nan])


@_precisa
@pytest.mark.parametrize("semente", range(4))
def test_pontos_iguais_as_contas_em_numpy(semente):
    rng = np.random.default_rng(semente)
    n = 5000
    base, dire = rng.normal(size=(n, 3)) * 40.0, rng.normal(size=(n, 3))
    valor = rng.normal(size=n) * [1.0, 1e-30, 1e3, 1e39][semente]
    valor[:5] = [math.nan, math.inf, -math.inf, 0.0, -0.0]
    escala = [0.7, 1.3e-3, 1 / 3, 1.0][semente]
    topo = rng.permutation(2 * n)[:n].astype(np.int64)
    molde = rng.normal(size=(2 * n, 3)).astype(np.float32)
    with np.errstate(all="ignore"):
        esperado = base + (valor * escala)[:, None] * dire
        xyz_esp = molde.copy()
        xyz_esp[topo] = esperado
    desenho, xyz = np.empty((n, 3)), np.empty_like(molde)
    PONTOS(base, valor, escala, dire, topo, molde, desenho, xyz)
    _bits(esperado, desenho)
    _bits(xyz_esp, xyz)


@_precisa
def test_extremos_iguais_ao_python():
    rng = np.random.default_rng(1)
    m = rng.integers(1, 12, 3000)
    vals = np.round(rng.normal(size=int(m.sum())), 1)         # muitos empates, e +0/−0
    vals[rng.random(len(vals)) < 0.1] = -0.0
    vals[:2] = [math.inf, -math.inf]
    o = np.concatenate([[0], np.cumsum(m)[:-1]]).astype(np.int64)
    a, b = np.empty(len(m), dtype=np.int64), np.empty(len(m), dtype=np.int64)
    EXTREMOS(vals, o, a, b)
    for i, (de, q) in enumerate(zip(o.tolist(), m.tolist())):
        v = vals[de:de + q].tolist()
        assert (a[i], b[i]) == (v.index(max(v)), v.index(min(v)))


@_precisa
def test_erros():
    z = np.zeros
    with pytest.raises(ValueError):                             # linha fora do molde
        PONTOS(z((1, 3)), z(1), 1.0, z((1, 3)), np.array([2]), z((2, 3), np.float32), np.empty((1, 3)),
               np.empty((2, 3), np.float32))
    a, b = np.empty(2, np.int64), np.empty(2, np.int64)
    for vals, o in ((z(3), [0, 3]), (z(3), [2, 1]), (z(3), [-1, 1]), (np.array([0.0, math.nan]), [0, 1])):
        with pytest.raises(ValueError):
            EXTREMOS(vals, np.array(o, dtype=np.int64), a, b)


@_precisa
def test_hachuras_e_cores_repartidas():
    """Quantidade acima do mínimo por linha (16 mil): o resultado de uma vez é o dos pedaços pequenos, feitos em série."""
    rng = np.random.default_rng(3)
    n, h, passo = 20_000, 150_001, 10_000
    desenho, vals = rng.normal(size=(n, 3)) * 30, rng.normal(size=n) * 30
    k0 = rng.integers(0, n, h).astype(np.int64)
    k1, f = np.minimum(k0 + 1, n - 1), rng.random(h)
    molde = rng.normal(size=(2 * h, 3)).astype(np.float32)
    rs = vz._nucleo_hachuras()
    xyz, val = np.empty_like(molde), np.empty(h)
    rs(desenho, vals, k0, k1, f, molde, xyz, val)
    lajes = rng.random(h) < 0.5
    pedacos = [slice(i, i + passo) for i in range(0, h, passo)]
    x2, v2 = np.empty_like(molde), np.empty(h)
    for p in pedacos:
        d = slice(2 * p.start, min(2 * p.stop, 2 * h))
        x, v = np.empty_like(molde[d]), np.empty(len(f[p]))
        rs(desenho, vals, k0[p], k1[p], f[p], molde[d], x, v)
        x2[d], v2[p] = x, v
    _bits(x2, xyz)
    _bits(v2, val)
    for em_bytes in (True, False):
        tudo = ve.cores_tqs(val, -60.0, 70.0, laje=lajes, fator=0.6, repetir=2, em_bytes=em_bytes)
        partes = [ve.cores_tqs(val[p], -60.0, 70.0, laje=lajes[p], fator=0.6, repetir=2, em_bytes=em_bytes)
                  for p in pedacos]
        _bits(np.concatenate(partes), tudo)
    k0[-1] = n                                                  # erro no último pedaço: acusado
    with pytest.raises(ValueError):
        rs(desenho, vals, k0, k1, f, molde, xyz, val)


@_precisa
def test_atores_iguais_com_e_sem_as_funcoes_novas():
    """Uma grelha real: os atores iguais com o núcleo e com um núcleo anterior (sem as duas funções: contas em numpy)."""
    from test_ve18_troca_combinacao import _arr, _poly, grelha
    snap, res, combs, _av = grelha.__wrapped__()
    for grandeza in ("My", "Vz", "D"):
        cena = ve.cena(snap, res, combs[0], grandeza, divisoes=5)
        com = vz.atores_diagramas(cena, 0.7)
        guardado = list(vz._NUCLEO_VE26)
        vz._NUCLEO_VE26[:] = [(None, None)]
        try:
            sem = vz.atores_diagramas(cena, 0.7)
        finally:
            vz._NUCLEO_VE26[:] = guardado
        assert set(com) == set(sem)
        for nome in ("linha", "cheio", "hachura"):
            if nome in com:
                pa, pb = _poly(com, nome), _poly(sem, nome)
                _bits(_arr(pa.GetPoints().GetData()), _arr(pb.GetPoints().GetData()))
                _bits(_arr(pa.GetPointData().GetScalars()), _arr(pb.GetPointData().GetScalars()))
        ra, rb = (x["valores"][0].GetMapper().GetInputAlgorithm().GetInput() for x in (com, sem))
        ta, tb = (r.GetPointData().GetAbstractArray("rotulos") for r in (ra, rb))
        assert [ta.GetValue(i) for i in range(ta.GetNumberOfValues())] == \
            [tb.GetValue(i) for i in range(tb.GetNumberOfValues())]
        _bits(_arr(ra.GetPoints().GetData()), _arr(rb.GetPoints().GetData()))


def test_rotulos_num_formato_so():
    rng = np.random.default_rng(5)
    vs = [0.0, -0.0, 0.004, -0.004, 0.005, -0.005, 0.015, 2.675, -2.675, 10.0, -10.0, -100.0, 998.996, 999.0, -999.0,
          999.995, 999.999, 1000.0, -1234.567, 1234567.891, 1e15, 0.125, 0.375, -20.001, *(rng.normal(size=5000) * 3),
          *(rng.normal(size=5000) * 800), *(np.arange(-2000, 2000) / 200.0)]
    vs = [float(v) for v in vs]
    for casas in (0, 1, 2, 3):
        assert vz._fmt_lista(vs, casas) == [vz._fmt(v, casas) for v in vs]
    assert vz._fmt_lista([]) == []


def test_barras_do_elemento():
    from test_ve18_troca_combinacao import grelha
    snap, res, combs, _av = grelha.__wrapped__()
    cena = ve.cena(snap, res, combs[0], "My", divisoes=5)
    els = {d.elemento_id for d in cena.diagramas.values()}
    for e in (*els, "", "não existe"):
        assert cena.barras_do_elemento(e) == frozenset(b for b, d in cena.diagramas.items() if d.elemento_id == e)
