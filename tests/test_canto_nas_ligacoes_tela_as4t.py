"""AS.4t: o canto da treliça na lista «Ligações do projeto» e na calculadora ligada ao nó."""
from __future__ import annotations

import numpy as np
import pytest
from test_canto_nas_ligacoes_do_projeto_as4t import cantos, girada
from test_ligacoes_do_projeto_tela_met29 import _aprovado, item_da

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp


@pytest.fixture
def j(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.g = girada()
    janela.definir_projeto(janela.g.projeto)
    yield janela
    janela.ligacoes.fechar()


def test_do_canto_ao_3d_pela_calculadora(j, monkeypatch):
    e = j.projeto.edificios[0]
    aberta = j.ligacoes.criar(cantos(j.g))
    calc = aberta.calc
    [x] = e.ligacoes_projeto
    assert (x.no, x.origem, len(x.lugares)) == (lgp.CANTO, lgp.DO_PORTICO, 2)
    # a tela lê e devolve a mesma entrada; a inclinação passa pelo campo, em décimos de %
    da_tela = aberta.entrada()
    assert da_tela["portico"]["angulo"] == pytest.approx(x.entrada["portico"]["angulo"], abs=0.03) and da_tela["portico"]["misula"] == "nenhuma"
    assert {**da_tela, "portico": 0} == {**x.entrada, "portico": 0} and not aberta.mudada
    assert calc.tipo.count() == 1 and calc.tipo.currentData() == lt.CANTO
    # os seis esforços do banzo e a força da diagonal
    assert [calc.casos.horizontalHeaderItem(c).text().split("\n")[0] for c in range(calc.casos.columnCount())][-1] == "N D1" and calc.casos.columnCount() == 8
    # a inclinação, os perfis e as barras vêm do modelo; quantos parafusos, não
    assert not calc.inclinacao.isEnabled() and calc.mais_barra.isHidden() and not calc.barras.cellWidget(0, 1).isEnabled()
    calc.barras.item(0, 3).setText("3")
    assert aberta.mudada and [d["n"] for d in aberta.entrada()["diagonais"]] == [3]
    monkeypatch.setattr(lm, "calcular", lambda g, avanco=None: _aprovado(g))
    monkeypatch.setattr(calc, "_mostrar", lambda r: setattr(calc, "resultado", r))
    assert calc.calcular() and aberta.importar_bt.isEnabled(), calc.faixa.texto.text()
    aberta.importar_bt.click()
    assert sorted(m.tipo for m in e.ligacoes_metalicas) == sorted([lgm.TOPO, lgm.NO] * 2) and "No 3D" in calc.faixa.texto.text()
    assert il.cantos_aceitos(j.projeto, e, j.ligacoes.chave()) == {m.id for m in e.ligacoes_metalicas}
    calc.close()


def test_a_lista_com_o_canto(j, qtbot):
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    qtbot.waitUntil(lambda: lista.vazia.isHidden())
    x = next(x for x in j.projeto.edificios[0].ligacoes_projeto if x.no == lgp.CANTO)
    item = item_da(lista, x.nome)
    assert item.text(1) == 'W 150 × 22,5 e L 2" × 1/4" em W 150 × 22,5' and "Canto de treliça" in item.text(2)
    # as normais são as do banzo e as da diagonal: uma comprime e a outra traciona
    casos = np.array(list(x.entrada["casos"].values()))
    assert casos[:, 0].min() < 0 < casos[:, 6].max() and "N +" in item.text(3) and "N −" in item.text(3) and item.childCount() == 2
    assert item.child(0).text(0) == "TS1-BS1 e TS1-D1 com TS1-M1"
