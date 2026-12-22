"""VE.18 (21/12/2026): troca de combinação do visualizador de esforços sem mudar o desenho.

Oráculos no próprio teste (as contas de antes, valor a valor, escritas aqui):
- contagem das âncoras de `ve.cores_tqs` por ceil(x) × `bisect_left` nas âncoras inteiras (o searchsorted de antes);
- `vz._fmt_lista` × `vz._fmt` valor a valor (round do Python, zero sem sinal, separadores brasileiros);
- pontos, valores e cores da faixa, hachuras e rótulos de `vz.atores_diagramas` × montagem manual pelos
  `PontoDiagrama` da cena (a linha do diagrama e o eixo de cada barra, a cor de cada ponto por `ve.cor_tqs`);
- a seleção na ordem da cena, sem percorrer as barras (`_DiagramasEmVetor.na_ordem`).
"""
from __future__ import annotations

import bisect
import math
import random

import numpy as np
import pytest

from estructo.analitico import visualizador_esforcos as ve
from estructo_ui.janelas import visualizador_esforcos as vz


def test_contagem_das_ancoras_por_ceil_igual_a_busca():
    """As âncoras das barras são 0..13: nº de âncoras < x (bisect_left) = ceil(x) em [0, 14]. As cores de valores
    exatamente sobre as âncoras e em volta delas saem iguais às de `cor_tqs`, valor a valor."""
    ancoras = [float(k) for k in range(ve.N_FAIXAS)]
    lo, hi = -70.0, 70.0
    passo = (hi - lo) / ve.N_FAIXAS
    xs = [k / 4.0 for k in range(-12, 4 * 16)] + [math.nextafter(k, -math.inf) for k in range(15)] + \
         [math.nextafter(k, math.inf) for k in range(-1, 15)]
    for x in xs:
        assert min(max(math.ceil(x), 0), 14) == bisect.bisect_left(ancoras, x)
    vs = [hi - passo * (x + 0.5) for x in xs] + [math.nan, math.inf, -math.inf]
    leg = ve.legenda_tqs(lo, hi)
    for laje in (False, True):
        assert ve.cores_tqs(vs, lo, hi, leg, laje=laje).tolist() == \
            [list(ve.cor_tqs(v, lo, hi, leg, laje=laje)) for v in vs]


def test_fmt_lista_igual_a_fmt():
    r = random.Random(18)
    vs = [r.uniform(-5000.0, 5000.0) for _ in range(3000)] + [r.uniform(-0.02, 0.02) for _ in range(500)]
    vs += [0.0, -0.0, 0.004, -0.004, 0.005, -0.005, 0.015, 2.675, -2.675, 1234567.891, -1e-300, math.nan, math.inf,
           -math.inf, 999.995, -999.995]
    assert vz._fmt_lista(vs) == [vz._fmt(v) for v in vs]


@pytest.fixture(scope="module")
def grelha():
    from test_global_rapido_pg23 import _caso_duas_plantas

    from estructo.analitico import vista as va
    proj, ed = _caso_duas_plantas()
    chave = next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1])
    return vz.resolver_modelo(proj, ed, chave)


def _arr(a):
    from vtkmodules.util.numpy_support import vtk_to_numpy
    return vtk_to_numpy(a)


def _na_placa(cores):
    """VE.21: as cores como o VTK as entrega à placa (RGBA em bytes, pela conversão do próprio VTK com
    `SetColorModeToDirectScalars`): cores em float e em bytes comparadas pelo que é desenhado."""
    from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy
    from vtkmodules.vtkCommonDataModel import vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkPolyDataMapper
    a = np.asarray(cores)
    arr = cores if not isinstance(cores, np.ndarray) and hasattr(cores, "GetNumberOfTuples") else numpy_to_vtk(
        np.ascontiguousarray(a, dtype=a.dtype if a.dtype == np.uint8 else np.float64).reshape(-1, 3), deep=True)
    pd = vtkPolyData()
    pd.GetPointData().SetScalars(arr)
    m = vtkPolyDataMapper()
    m.SetInputData(pd)
    m.SetColorModeToDirectScalars()
    m.ScalarVisibilityOn()
    return vtk_to_numpy(m.MapScalars(1.0)).copy()


def _poly(atores, nome):
    return atores[nome][0].GetMapper().GetInput()


@pytest.mark.parametrize("grandeza", ["My", "Vz"])
def test_atores_iguais_a_montagem_pelos_pontos(grelha, grandeza):
    """Oráculo: os pontos de cada barra montados à mão pelos `PontoDiagrama` (topo = base + valor·escala·direção, na
    ordem das estações, e depois o eixo), em float32 como os InsertNextPoint de antes; a cor de cada ponto por
    `cor_tqs` (o eixo da laje na escala da laje); hachuras pelas estações vizinhas; rótulos pelo `_fmt`."""
    from estructo.analitico import visualizador_grelha as vg
    snap, res, combs, _av = grelha
    av = ve.avaliador(snap, res)
    escala = 0.7
    for c in (combs[0], vg.envoltorias(combs)[0]):
        cena = ve.cena(snap, res, c, grandeza, divisoes=5, avaliador=av)
        assert cena.vetores is not None
        atores = vz.atores_diagramas(cena, escala)
        lo = vz.apresentar(cena.minimo, grandeza)[0]
        hi = vz.apresentar(cena.maximo, grandeza)[0]
        leg = ve.legenda_escala(ve.ESCALA_PADRAO, lo, hi)
        pts, vals, cores, tipos = [], [], [], []
        for d in cena.diagramas.values():
            laje = d.tipo == "laje"
            tipos.append(laje)
            topo = [tuple(b + p.valor * escala * u for b, u in zip(p.base, p.direcao)) for p in d.pontos]
            v = [vz.apresentar(p.valor, grandeza)[0] for p in d.pontos]
            pts += topo + [p.base for p in d.pontos]
            vals += v + v
            cores += [ve.cor_tqs(x, lo, hi, leg) for x in v] + [ve.cor_tqs(x, lo, hi, leg, laje=laje) for x in v]
        assert any(tipos) and not all(tipos)             # barras e lajes no caso
        poly = _poly(atores, "cheio")
        assert _arr(poly.GetPoints().GetData()).tolist() == np.array(pts, dtype=np.float32).tolist()
        pd = poly.GetPointData()
        assert _arr(pd.GetArray("valor")).tolist() == vals
        # VE.21: as cores vão em bytes; o oráculo (`cor_tqs`) e elas comparados como o VTK os desenha
        assert _arr(pd.GetArray("faixa")).dtype == np.uint8
        assert np.array_equal(_na_placa(pd.GetArray("faixa")), _na_placa(np.array(cores, dtype=np.float64)))
        # hachuras: base e topo de cada linha em float32; a cor da ponta, escurecida, nas duas pontas
        h = _poly(atores, "hachura")
        hp = _arr(h.GetPoints().GetData())
        hc = _arr(h.GetPointData().GetScalars())
        assert hp.dtype == np.float32 and len(hp) == len(hc) and len(hp) % 2 == 0
        assert (hc[0::2] == hc[1::2]).all()
        # rótulos: o texto de cada um é o `_fmt` do valor da estação marcada (achada pela posição do topo)
        rot = atores["valores"][0].GetMapper().GetInputAlgorithm().GetInputDataObject(0, 0)
        rp = _arr(rot.GetPoints().GetData())
        topos = np.array(pts, dtype=np.float32)
        indice = {tuple(p): k for k, p in enumerate(topos.tolist())}
        textos = [rot.GetPointData().GetAbstractArray("rotulos").GetValue(i) for i in range(rot.GetNumberOfPoints())]
        pri = _arr(rot.GetPointData().GetArray("prioridade")).tolist()
        brutos = [v for d in cena.diagramas.values() for v in [p.valor for p in d.pontos] * 2]
        vmax = max(abs(cena.maximo), abs(cena.minimo)) or 1.0
        assert len(textos) > 0
        for p, t, pr in zip(rp.tolist(), textos, pri):
            k = indice[tuple(p)]
            assert t == vz._fmt(vals[k])
            assert pr == int(1000 * abs(brutos[k]) / vmax)


def test_selecao_na_ordem_da_cena(grelha):
    snap, res, combs, _av = grelha
    cena = ve.cena(snap, res, combs[0], "My", divisoes=5, avaliador=ve.avaliador(snap, res))
    ids = list(cena.diagramas)
    escolha = frozenset([ids[-1], ids[0], ids[len(ids) // 2], "não-existe"])
    assert cena.diagramas.na_ordem(escolha) == [b for b in ids if b in escolha]
    a = vz.ator_selecao(cena, escolha)
    poly = a.GetMapper().GetInput()
    esperado = []
    for b in (ids[0], ids[len(ids) // 2], ids[-1]):
        d = cena.diagramas[b]
        esperado += [d.pontos[0].base, d.pontos[-1].base]
    assert _arr(poly.GetPoints().GetData()).tolist() == np.array(esperado, dtype=np.float32).tolist()
    assert vz.ator_selecao(cena, frozenset()) is None
