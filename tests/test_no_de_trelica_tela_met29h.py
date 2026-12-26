"""MET.29h: o nó de treliça na lista de ligações e na calculadora ligada ao projeto."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from test_ligacoes_do_projeto_tela_met29 import _aprovado, item_da
from test_no_de_trelica_no_3d_met29h import com_pilar, no_da_altura

from estructo.aco import ligacao_tipos as lt
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import nos_metalicos as nm


@pytest.fixture
def j(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.g = com_pilar()
    janela.g.e.nos_metalicos.append(nm.NoMetalico(ponto=(19.7, 0.0, 6.0), cargas=[nm.CargaNoNo(fx=25.0)]))          # o pilar é um poste: as diagonais levam 25·√2
    janela.definir_projeto(janela.g.projeto)
    yield janela
    janela.ligacoes.fechar()


def test_do_no_ao_3d_pela_calculadora(j, monkeypatch):
    from estructo.aco import ligacao_mef as lm
    e = j.projeto.edificios[0]
    aberta = j.ligacoes.criar([no_da_altura(j.g, 0.6 * k) for k in (1, 2, 3)])
    calc = aberta.calc
    [x] = e.ligacoes_projeto
    assert x.no == lgp.TRELICA and x.origem == lgp.DO_PORTICO
    for d1, d2 in x.entrada["casos"].values():               # zigue-zague a 45° sem travessas: no mesmo nó uma traciona e a outra comprime
        assert d1 * d2 < 0
    # a conta fechada é a do painel, em `test_normais_do_no_na_mesma_combinacao`; aqui só a ordem de grandeza, porque os banzos também levam cortante
    assert 25 < max(abs(v) for c in x.entrada["casos"].values() for v in c) < 75
    # a tela lê e devolve a mesma entrada, com a quina, a face e os casos por barra
    assert aberta.entrada() == x.entrada and not aberta.mudada
    assert calc.tipo.count() == 1 and calc.tipo.currentData() == lt.TRELICA and calc.apoio.currentData() == lt.ALMA
    assert [calc.casos.horizontalHeaderItem(c).text().split("\n")[0] for c in range(calc.casos.columnCount())] == ["Caso", "N D1", "N D2"]
    # vem do modelo tudo da barra, menos quantos parafusos
    assert calc.mais_barra.isHidden() and not calc.no_x.isEnabled() and not calc.barras.cellWidget(0, 1).isEnabled()
    assert not calc.barras.item(0, 2).flags() & Qt.ItemFlag.ItemIsEditable and calc.barras.item(0, 3).flags() & Qt.ItemFlag.ItemIsEditable
    calc.barras.item(0, 3).setText("3")
    assert aberta.mudada and [d["n"] for d in aberta.entrada()["diagonais"]] == [3, 2]
    assert [(d["vira"], d["atras"]) for d in aberta.entrada()["diagonais"]] == [(d["vira"], d["atras"]) for d in x.entrada["diagonais"]]
    calc.sugerir()
    assert [d["n"] for d in aberta.entrada()["diagonais"]] == [3, 2]
    monkeypatch.setattr(lm, "calcular", lambda g, avanco=None: _aprovado(g))
    monkeypatch.setattr(calc, "_mostrar", lambda r: setattr(calc, "resultado", r))
    assert calc.calcular() and aberta.importar_bt.isEnabled(), calc.faixa.texto.text()
    aberta.importar_bt.click()
    assert len(e.ligacoes_metalicas) == 3 and "No 3D" in calc.faixa.texto.text()
    assert sorted(len(q.lugares) for q in e.parafusos_metalicos) == [2] * 3 + [3] * 3
    calc.close()


def test_reabrir_guarda_a_medida_mudada(j):
    aberta = j.ligacoes.criar([no_da_altura(j.g, 0.6)])
    [x] = j.projeto.edificios[0].ligacoes_projeto
    aberta.calc.t_chapa.setValue(16.0)
    assert aberta.guardar()
    aberta.calc.close()
    de_novo = j.ligacoes.abrir(x.id)
    assert de_novo.calc.t_chapa.value() == 16.0 and not de_novo.mudada
    de_novo.calc.close()


def test_lista_com_o_no_de_trelica(j, qtbot):
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    qtbot.waitUntil(lambda: lista.vazia.isHidden())
    x = next(x for x in j.projeto.edificios[0].ligacoes_projeto if x.no == lgp.TRELICA)
    item = item_da(lista, x.nome)
    assert item.text(1) == 'L 2" × 3/16" em W 150 × 22,5' and item.text(2) == "Nó de treliça com chapa"
    assert "N" in item.text(3) and "M " not in item.text(3)
    assert item.childCount() == len(x.lugares) and " e " in item.child(0).text(0)


def test_painel_da_chapa_de_no_tem_os_campos_por_barra(j):
    """A macro posta à mão também aceita furos, recuos e comprimento soldado, e esconde o que não vale."""
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.vista_trabalho.ligacoes import PainelLigacao
    painel = PainelLigacao()
    painel.abrir(lgm.NO)
    assert {"recuos", "gabaritos", "quantidades", "eixo", "pe"} <= set(painel.campos)
    painel.deleteLater()
