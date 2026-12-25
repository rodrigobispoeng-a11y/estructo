"""SE.10e (25/12/2026): a troca de combinação da bacia de recalques mais rápida, com a mesma tela. Oráculos: a imagem com os rótulos todos novos, pixel a
pixel, e as larguras de coluna do próprio Qt. À parte das contas: o Windows hospedado que compila o núcleo não tem OpenGL."""
import numpy as np
import pytest

from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo_ui.janelas import bacia_visualizador as bv
from tests.test_bacia_visualizador_se10d import _visualizador


@pytest.fixture(autouse=True)
def _sem_modelo_guardado():
    mc._ULTIMO.clear()
    yield
    mc._ULTIMO.clear()


def _imagem(j):
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    janela = j.vista.renderer.ren.GetRenderWindow()
    janela.Render()
    f = vtkWindowToImageFilter()
    f.SetInput(janela)
    f.ReadFrontBufferOff()
    f.Update()
    return vtk_to_numpy(f.GetOutput().GetPointData().GetScalars()).copy()


def _na_cena(j):
    props = j.vista.renderer.ren.GetViewProps()
    return [props.GetItemAsObject(i) for i in range(props.GetNumberOfItems())]


def test_rotulos_reaproveitados_dao_a_mesma_imagem(monkeypatch, qtbot):
    j, m = _visualizador(monkeypatch, qtbot, [300.0, 900.0, 200.0])
    j.resize(900, 600)
    j.acao_recalques.setChecked(True)
    rotulos = list(j._atores["valores"])
    j.escolher(j.edificio.pilares[1].id)
    nome = ba.de_servico(m)[-1].nome
    j.combinacao_bacia.setCurrentIndex(j.combinacao_bacia.findData(nome))
    novos = j._atores["valores"]
    assert all(a is b for a, b in zip(novos, rotulos)) and len(rotulos) >= 3
    com = _imagem(j)
    ren = j.vista.renderer.ren
    for a in novos:
        ren.RemoveViewProp(a)
    j._atores["valores"] = []                                            # sem os de antes: todos novos
    j._desenhar_diagramas()
    assert not any(a in novos for a in j._atores["valores"])
    assert [a.GetInput() for a in j._atores["valores"]] == [a.GetInput() for a in novos]
    assert com.std() > 0.0 and np.array_equal(com, _imagem(j))


def test_rotulos_que_sobram_saem_da_cena(monkeypatch, qtbot):
    j, _m = _visualizador(monkeypatch, qtbot)
    j.acao_recalques.setChecked(True)
    vistos = list(j._atores["valores"])
    for modo in ("todos", "extremos", "nenhum", "todos"):
        j.modo_valores = modo
        j._desenhar_diagramas()
        agora = j._atores["valores"]
        vistos += [a for a in agora if a not in vistos]
        cena = _na_cena(j)
        assert [a for a in cena if a in vistos] == list(agora)           # só eles, uma vez cada um e na ordem
    j.acao_recalques.setChecked(False)
    assert not any(a in vistos for a in _na_cena(j))


def test_colunas_com_a_largura_do_qt(monkeypatch, qtbot):
    from PySide6.QtWidgets import QTableWidget
    j, m = _visualizador(monkeypatch, qtbot)
    j.show()
    j.acao_recalques.setChecked(True)
    for c in (None, *(c.nome for c in ba.de_servico(m))):
        j.combinacao_bacia.setCurrentIndex(j.combinacao_bacia.findData(c))
        assert j.tabela._larguras is not None
        colunas = range(j.tabela.columnCount())
        assert [j.tabela.sizeHintForColumn(k) for k in colunas] == [QTableWidget.sizeHintForColumn(j.tabela, k) for k in colunas]
        textos = [[j.tabela.item(i, k).text() for k in colunas] for i in range(j.tabela.rowCount())]
        assert textos == [celulas for _p, celulas, _ok in bv.tabela(j.recalques)[1]]
    j.acao_recalques.setChecked(False)
    j.escolher(j.edificio.pilares[0].id)                                 # outra tabela: mede o Qt
    assert j.tabela._larguras is None
