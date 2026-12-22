"""VE.30 (22/12/2026): a troca de combinação nos deslocamentos sem refazer a indeformada. Oráculo: a indeformada ponto a
ponto, pelos `PontoDiagrama` da cena (o caminho de antes)."""
import copy

import pytest
from vtkmodules.util.numpy_support import vtk_to_numpy

from estructo.analitico import visualizador_esforcos as ve
from estructo_ui.janelas import visualizador_esforcos as vz
from test_ve24_limites_da_cena import janela  # noqa: F401  (fixture)
from test_ve_visualizador_rapido import grelha  # noqa: F401  (fixture)


def _dados(ator):
    malha = ator.GetMapper().GetInput()
    lin = malha.GetLines()
    return (vtk_to_numpy(malha.GetPoints().GetData()).tobytes(), vtk_to_numpy(lin.GetOffsetsArray()).tolist(),
            vtk_to_numpy(lin.GetConnectivityArray()).tolist(), ator.GetProperty().GetOpacity())


def _na_cena(j, ator):
    props = j.vista.renderer.ren.GetViewProps()
    return sum(props.GetItemAsObject(i) is ator for i in range(props.GetNumberOfItems()))


def test_indeformada_dos_vetores_igual_a_ponto_a_ponto(grelha):  # noqa: F811
    snap, res, combs, _av = grelha
    cena = ve.cena(snap, res, combs[0], "D", divisoes=5)
    pelos_pontos = copy.copy(cena)
    pelos_pontos.vetores = None
    assert _dados(vz.ator_indeformada(cena)) == _dados(vz.ator_indeformada(pelos_pontos))


def test_indeformada_fica_na_cena_enquanto_serve(janela):  # noqa: F811
    j = janela
    j.resultado.setCurrentIndex(j.resultado.findData("D"))
    a = j._atores["indeformada"][0]
    for i in (*range(1, j.combinacao.count()), 0):
        j.combinacao.setCurrentIndex(i)
        assert j._atores["indeformada"] == [a] and _na_cena(j, a) == 1
        assert _dados(a) == _dados(vz.ator_indeformada(j.cena))
    j.acao_indeformada.setChecked(False)
    assert "indeformada" not in j._atores and _na_cena(j, a) == 0
    j.acao_indeformada.setChecked(True)
    b = j._atores["indeformada"][0]
    assert _na_cena(j, b) == 1
    j.discretizacao.setValue(j.discretizacao.value() + 1)               # outras estações: outra indeformada
    c = j._atores["indeformada"][0]
    assert c is not b and _na_cena(j, b) == 0 and _na_cena(j, c) == 1
    j.resultado.setCurrentIndex(j.resultado.findData("My"))
    assert "indeformada" not in j._atores and _na_cena(j, c) == 0


def test_erro_no_meio_nao_deixa_a_indeformada_na_cena(janela, monkeypatch):  # noqa: F811
    j = janela
    j.resultado.setCurrentIndex(j.resultado.findData("D"))
    a = j._atores["indeformada"][0]

    def ruim(*_a, **_k):
        raise RuntimeError("no meio")
    with monkeypatch.context() as m:
        m.setattr(vz, "atores_diagramas", ruim)
        with pytest.raises(RuntimeError):
            j._desenhar_diagramas()
    j.resultado.setCurrentIndex(j.resultado.findData("My"))
    assert _na_cena(j, a) == 0 and "indeformada" not in j._atores
