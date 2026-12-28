"""Revisão do 3D linha a linha (26/12/2026): a cor nova chega às peças transparentes e às selecionadas.

Oráculo: a cor dada, à mão: vermelho puro (1; 0; 0) no lote transparente; na seleção, a mesma cor vezes a tinta da seleção."""
from __future__ import annotations

import os

import numpy as np
import pytest

pytest.importorskip("PySide6")
pytest.importorskip("vtkmodules")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.test_cena3d import _edificio  # noqa: E402

VERMELHO = (1.0, 0.0, 0.0)


@pytest.fixture()
def vista(qtbot):
    from estructo_ui.vista3d.widget import Vista3D
    v = Vista3D()
    qtbot.addWidget(v)
    v.carregar(_edificio())
    v.desenhar_agora()
    yield v
    v.fechar()


def _cores(lote) -> set[tuple]:
    from vtkmodules.util.numpy_support import vtk_to_numpy
    dados = lote.solido.GetMapper().GetInput().GetCellData().GetScalars()
    return {tuple(int(c) for c in linha[:3]) for linha in np.unique(vtk_to_numpy(dados), axis=0)}


def _viga(v) -> str:
    return next(p.elemento_id for p in v.cena.prismas() if p.tipo == "Viga")


def test_cor_nova_com_os_modelos_transparentes(vista):
    vista.cena.definir_opacidade_modelos(0.5)
    vista.desenhar_agora()
    lote = vista.renderer.lote_transparente
    assert (255, 0, 0) not in _cores(lote)
    vista.renderer.definir_cores({_viga(vista): VERMELHO})
    vista.desenhar_agora()
    assert (255, 0, 0) in _cores(lote)
    vista.renderer.definir_cores({})
    vista.desenhar_agora()
    assert (255, 0, 0) not in _cores(lote)


def test_cor_nova_no_elemento_selecionado(vista):
    from estructo_ui.vista3d.renderer_vtk import TINTA_SELECAO
    r, viga = vista.renderer, _viga(vista)
    r.selecao_contorno = True
    vista.cena.selecionar([viga])
    vista.desenhar_agora()
    tingido = tuple(round(min(255.0, 255.0 * c * t)) for c, t in zip(VERMELHO, TINTA_SELECAO))
    r.definir_cores({viga: VERMELHO})
    vista.desenhar_agora()
    assert _cores(r.lote_selecao) == {tingido}


def test_estilo_novo_no_elemento_selecionado(vista):
    import copy

    from estructo_ui.vista3d.renderer_vtk import TINTA_SELECAO
    r = vista.renderer
    r.selecao_contorno = True
    vista.cena.selecionar([_viga(vista)])
    vista.desenhar_agora()
    estilo = copy.deepcopy(r.estilo)
    estilo.cores["Viga"] = VERMELHO
    vista.cena.definir_estilo(estilo)
    vista.desenhar_agora()
    tingido = tuple(round(min(255.0, 255.0 * c * t)) for c, t in zip(VERMELHO, TINTA_SELECAO))
    assert _cores(r.lote_selecao) == {tingido}
