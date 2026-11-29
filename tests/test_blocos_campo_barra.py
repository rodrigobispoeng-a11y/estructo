"""Q.8b13: barra de cores do campo de tensões como a das referências do All-Block: hachura nas faixas apagadas,
marca do valor de referência do concreto e «mostrar todas».

Oráculos:
1. fcd = fck/γc, γc = 1,4 (NBR 6118:2023, 12.3.3 e tabela 12.1): fck = 5 MPa → fcd = 3,5714 MPa; a marca fica na
   altura linear da escala, ry + (fcd − lo)/(hi − lo)·rh.
2. A hachura de uma faixa apagada fica toda dentro do retângulo da faixa e a 45° (Δx = Δy).
"""
import dataclasses

import pytest

from estructo.fundacoes.blocos.contrato import Carregamento, Esforcos
from tests.test_blocos_campo_leitura import _meio_da_faixa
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


def test_hachura_so_na_faixa_apagada(janela):
    v = janela.vista
    v.clicar(*_meio_da_faixa(v, 2))
    g = v.geometria_marcas()
    rx, ry, rw, rh = v.retangulo_barra()
    y0, y1 = ry + 2 * rh / 10, ry + 3 * rh / 10
    assert g["hachura"]
    for (xa, ya), (xb, yb) in g["hachura"]:
        assert rx - 1e-6 <= xa <= xb <= rx + rw + 1e-6
        assert y0 - 1e-6 <= ya <= yb <= y1 + 1e-6
        assert xb - xa == pytest.approx(yb - ya)
    assert v._marcas_barra                              # desenhada na vista


def test_marca_do_fcd_na_altura_da_escala(janela):
    v = janela.vista
    v.bloco = dataclasses.replace(v.bloco, fck=5.0)
    v.redesenhar()
    g = v.geometria_marcas()
    assert g["valor_fcd"] == pytest.approx(5.0 / 1.4)
    lo, hi = v._faixa_valores()
    rx, ry, rw, rh = v.retangulo_barra()
    (_, y), _ = g["fcd"]
    assert y == pytest.approx(ry + (5.0 / 1.4 - lo) / (hi - lo) * rh)
    janela.escolher("σ1")                               # na tração não há marca
    assert v.geometria_marcas()["fcd"] is None


def test_fcd_acima_da_escala_vai_para_a_nota(janela):
    v = janela.vista
    v.bloco = dataclasses.replace(v.bloco, fck=200.0)
    v.redesenhar()
    assert v.geometria_marcas()["fcd"] is None
    from vtkmodules.vtkRenderingCore import vtkTextActor
    textos = [a.GetInput() for a in v.ren.GetViewProps() if isinstance(a, vtkTextActor)]
    assert any("acima da escala" in (t or "") for t in textos)


def test_mostrar_todas(janela):
    v = janela.vista
    assert v.botao_todas.isHidden()
    v.clicar(*_meio_da_faixa(v, 4), duplo=True)
    v.clicar(*_meio_da_faixa(v, 6))
    assert not v.botao_todas.isHidden() and janela.apagar.currentData() == 4
    v.botao_todas.click()
    assert v.faixas_apagadas() == [] and janela.apagar.currentData() == 0 and v.botao_todas.isHidden()
