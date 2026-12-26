"""Q.8b11: no campo de tensões do bloco flexível, clique num ponto lê os valores e a barra de cores é clicável
(visual do All-Block, REF-BLOCOS/visual-allblock: «clique numa faixa para apagá-la; dois cliques: só ela e as de
cima»). VTK fora da tela; o clique é dado em pixel do VTK (origem embaixo à esquerda).

Oráculos (independentes da tela):
1. Clicar na posição de tela do nó da compressão máxima lê esse nó, com o valor de `Campo.extremo("σ3")` e o σ1 do
   tensor do nó pelos autovalores (numpy.linalg.eigvalsh, MPa = kPa/1000).
2. A barra tem 10 faixas iguais na altura: o clique no meio da faixa k (de baixo para cima) é a faixa k.
"""
import numpy as np
import pytest

from estructo.fundacoes.blocos.contrato import Carregamento, Esforcos
from tests.test_blocos_solido import _bloco4


@pytest.fixture
def janela(qtbot):
    from estructo_ui.blocos.campo_tensoes import JanelaBlocoFlexivel
    j = JanelaBlocoFlexivel(_bloco4(), Carregamento("c", {"P1": Esforcos(N=2000.0)}), passo=0.15)
    qtbot.addWidget(j)
    j.calcular()
    j.vista.janela.SetSize(900, 640)
    j.vista.janela.Render()
    return j


def _tela(v, p):
    from vtkmodules.vtkRenderingCore import vtkCoordinate
    c = vtkCoordinate()
    c.SetCoordinateSystemToWorld()
    c.SetValue(*p)
    return c.GetComputedDoubleDisplayValue(v.ren)


def _meio_da_faixa(v, k):
    rx, ry, rw, rh = v.retangulo_barra()
    return rx + rw / 2, ry + (k + 0.5) * rh / 10


def test_leitura_no_ponto_da_compressao_maxima(janela):
    v = janela.vista
    i, vmax = v.campo.extremo("σ3")
    lt = v.ler_ponto(*_tela(v, v._xyz[i]))
    assert lt is not None and lt["no"] == i
    assert lt["valor"] == pytest.approx(vmax)
    s = v.campo.tensoes[i] / 1000.0                     # Voigt σx σy σz τxy τyz τxz, kPa → MPa
    T = np.array([[s[0], s[3], s[5]], [s[3], s[1], s[4]], [s[5], s[4], s[2]]])
    ev = np.linalg.eigvalsh(T)
    assert lt["σ1"] == pytest.approx(ev[-1], abs=1e-9)
    assert lt["σ3"] == pytest.approx(-ev[0], abs=1e-9)  # compressão em módulo
    assert "MPa" in v.rotulo_leitura.text() and "σ1" in v.rotulo_leitura.text()
    janela.escolher("σ1")                               # trocar o campo mantém o ponto e troca o valor
    assert v.leitura["no"] == i and v.leitura["valor"] == pytest.approx(ev[-1], abs=1e-9)


def test_clique_fora_do_solido_apaga_a_leitura(janela):
    v = janela.vista
    v.ler_no(0)
    assert v.leitura is not None
    v.clicar(5, 5)
    assert v.leitura is None and "Clique num ponto" in v.rotulo_leitura.text()


def test_corte_esconde_a_leitura_do_lado_tirado(janela):
    v = janela.vista
    xs = v.campo.pontos[:, 0]
    i = int(np.argmax(xs))
    v.ler_no(i)
    assert v.leitura is not None
    janela.escolher("σ3", corte=("x", float(xs.min() + 0.5 * np.ptp(xs))))
    assert v.leitura is None


def _valores_desenhados(v):
    from vtkmodules.util.numpy_support import vtk_to_numpy
    out = []
    for a in v._atores_cor:
        arr = a.GetMapper().GetInput().GetPointData().GetScalars()
        if arr is not None:
            out.append(vtk_to_numpy(arr))
    return np.concatenate(out)


def test_um_clique_na_faixa_apaga_so_ela(janela):
    v = janela.vista
    lo, hi = v._faixa_valores()
    d = (hi - lo) / 10
    v.clicar(*_meio_da_faixa(v, 1))
    assert v.opcoes["ocultas"] == {1} and v.opcoes["apagar_abaixo"] == 0
    assert v.intervalos_visiveis() == [(0, 0), (2, 9)]
    vals = _valores_desenhados(v)
    folga = 1e-6 * (hi - lo)
    assert not np.any((vals > lo + d + folga) & (vals < lo + 2 * d - folga))   # nada dentro da faixa apagada
    assert np.any(vals < lo + d) and np.any(vals > lo + 2 * d)                  # as vizinhas continuam
    assert v._barra.GetLookupTable().GetTableValue(1)[3] == 0.0
    assert v._barra.GetLookupTable().GetTableValue(0)[3] == 1.0
    v.clicar(*_meio_da_faixa(v, 1))                     # de novo: a faixa volta
    assert v.opcoes["ocultas"] == frozenset() and v.intervalos_visiveis() == [(0, 9)]


def test_dois_cliques_deixam_so_ela_e_as_de_cima(janela):
    v = janela.vista
    v.clicar(*_meio_da_faixa(v, 3), duplo=True)
    assert v.opcoes["apagar_abaixo"] == 3 and janela.apagar.currentData() == 3
    lut = v._barra.GetLookupTable()
    assert [lut.GetTableValue(k)[3] for k in range(10)] == [0.0] * 3 + [1.0] * 7
    janela._opcoes()                                    # o seletor da barra de ferramentas já mostra o mesmo
    assert v.opcoes["apagar_abaixo"] == 3
    lo, hi = v._faixa_valores()
    assert _valores_desenhados(v).min() >= lo + 3 * (hi - lo) / 10 - 1e-6 * (hi - lo)
    v.clicar(*_meio_da_faixa(v, 3), duplo=True)         # dois cliques de novo: todas as faixas
    assert v.opcoes["apagar_abaixo"] == 0 and janela.apagar.currentData() == 0
