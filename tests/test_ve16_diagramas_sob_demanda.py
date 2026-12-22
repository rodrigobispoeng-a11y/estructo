"""VE.16 (20/12/2026, visualizador de esforços): na troca de combinação, os `Diagrama3D` da cena só são feitos quando
alguém os lê (`_DiagramasEmVetor`); a tela desenha pelos vetores. Antes, cada troca na 06-LAZER da OBRA-7 criava 16,5
mil diagramas que ninguém lia.

Otimização SEM mudança de resultado. Oráculo: a cena de antes (o mesmo avaliador com `fila` devolvendo None, que é o
dicionário montado barra a barra), comparada chave a chave e ponto a ponto, e os atores VTK feitos por ela.
"""
from __future__ import annotations

import pytest

from estructo.analitico import visualizador_esforcos as ve
from test_ve_visualizador_rapido import grelha  # noqa: F401 (fixture)


def _cena_de_antes(snap, res, c, g, monkeypatch):
    av = ve.avaliador(snap, res)
    with monkeypatch.context() as m:
        m.setattr(type(av), "fila", lambda *_a: None)
        return ve.cena(snap, res, c, g, divisoes=5, avaliador=av)


def _escolhas(combs):
    from estructo.analitico import visualizador_grelha as vg
    return [combs[0], combs[-1], vg.envoltorias(combs)[0]]


def test_cena_sob_demanda_igual_a_de_antes(grelha, monkeypatch):  # noqa: F811
    snap, res, combs, _av = grelha
    av = ve.avaliador(snap, res)
    for c in _escolhas(combs):
        for g in ("My", "Vz", "D"):
            cena = ve.cena(snap, res, c, g, divisoes=5, avaliador=av)
            antes = _cena_de_antes(snap, res, c, g, monkeypatch)
            assert isinstance(cena.diagramas, ve._DiagramasEmVetor)
            assert not isinstance(antes.diagramas, ve._DiagramasEmVetor)
            assert list(cena.diagramas) == list(antes.diagramas)          # mesmas chaves, mesma ordem
            assert len(cena.diagramas) == len(antes.diagramas) > 0
            for bid, d in antes.diagramas.items():
                novo = cena.diagramas[bid]
                assert novo is cena.diagramas[bid]                         # guardado: o mesmo objeto
                assert (novo.barra_id, novo.tipo, novo.elemento_id) == (d.barra_id, d.tipo, d.elemento_id)
                assert tuple(novo.pontos) == tuple(d.pontos)
                assert novo == d
            assert dict(cena.diagramas.items()) == dict(antes.diagramas.items())
            assert (cena.maximo, cena.minimo) == (antes.maximo, antes.minimo)
            assert "nao-existe" not in cena.diagramas and cena.diagramas.get("nao-existe") is None
            with pytest.raises(KeyError):
                cena.diagramas["nao-existe"]


def test_atores_iguais_sem_fazer_nenhum_diagrama(grelha, monkeypatch):  # noqa: F811
    from vtkmodules.util.numpy_support import vtk_to_numpy

    from estructo_ui.janelas import visualizador_esforcos as vz
    snap, res, combs, _av = grelha

    def arrays(atores):
        saida = {}
        for nome, lista in atores.items():
            for i, a in enumerate(lista):
                m = a.GetMapper()
                poly = m.GetInput() if hasattr(m, "GetInput") and m.GetInput() is not None else None
                if poly is None:
                    continue
                pd = poly.GetPointData()
                partes = [vtk_to_numpy(poly.GetPoints().GetData()).tobytes()] if poly.GetPoints() else []
                for celulas in (poly.GetLines(), poly.GetPolys()):
                    partes.append(vtk_to_numpy(celulas.GetConnectivityArray()).tobytes())
                for k in range(pd.GetNumberOfArrays()):
                    partes.append(vtk_to_numpy(pd.GetArray(k)).tobytes())
                saida[(nome, i)] = partes
        return saida
    av = ve.avaliador(snap, res)
    for c in _escolhas(combs):
        for g in ("My", "D"):
            for valores in ("extremos", "todos"):
                cena = ve.cena(snap, res, c, g, divisoes=5, avaliador=av)
                antes = _cena_de_antes(snap, res, c, g, monkeypatch)
                el = next(iter(antes.diagramas.values())).elemento_id
                sel = frozenset(b for b, d in antes.diagramas.items() if d.elemento_id == el)
                assert cena.barras_do_elemento(el) == antes.barras_do_elemento(el) == sel
                esperado = arrays(vz.atores_diagramas(antes, 0.7, valores=valores, selecionadas=sel))
                assert esperado
                sem_sel = arrays(vz.atores_diagramas(antes, 0.7, valores=valores))
                assert arrays(vz.atores_diagramas(cena, 0.7, valores=valores)) == sem_sel
                assert cena.diagramas._feitos == {}                        # nenhum diagrama feito para a tela
                assert arrays(vz.atores_diagramas(cena, 0.7, valores=valores, selecionadas=sel)) == esperado
                assert set(cena.diagramas._feitos) == {cena.diagramas._indice[b] for b in sel}   # só os escolhidos


def test_id_repetido_vai_pelo_caminho_de_antes(grelha):  # noqa: F811
    snap, res, _combs, _av = grelha
    av = ve.avaliador(snap, res)
    chave, estrutura = av.estrutura(snap, 5, ("pilar", "viga", "laje"), None, None, {n.id: n for n in snap.nos})
    assert av.fila(chave, estrutura) is not None
    repetida = [*estrutura, estrutura[0]]
    assert av.fila(("outra",), repetida) is None
