"""MET.29w: o banzo que acaba no nó, na calculadora, na lista de ligações e no campo das cargas."""
from __future__ import annotations

import pytest
from test_no_na_cumeeira_met29w import TC, a_cumeeira, no
from test_no_de_trelica_duas_pecas_met29j import tesoura

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import nos_metalicos as nm
from estructo_ui.janelas import calculadora_ligacao_metalica as cj


@pytest.fixture
def calc(qtbot):
    janela = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(janela)
    janela.tipo.setCurrentIndex(janela.tipo.findData(lt.TRELICA))
    janela.elemento.setValue(janela.elemento.maximum())
    return janela


def colunas(calc) -> list[str]:
    return [calc.casos.horizontalHeaderItem(c).text().split("\n")[0] for c in range(calc.casos.columnCount())]


def barras(calc) -> list[tuple[str, str]]:
    return [(calc.barras.item(i, 0).text(), calc.barras.item(i, 1).text()) for i in range(calc.barras.rowCount())]


def test_a_outra_metade_entra_e_sai_da_lista(calc):
    visivel = lambda: calc.secoes[cj.PILAR].layout_conteudo.itemAt(0).layout().isRowVisible(calc.banzo_acaba)  # noqa: E731
    assert not visivel()
    calc.banzo.setCurrentIndex(calc.banzo.findData("L"))
    assert visivel() and colunas(calc) == ["Caso", "N D1", "N D2"]
    calc.casos.item(0, 1).setText("7")
    calc.banzo_acaba.setChecked(True)
    assert colunas(calc) == ["Caso", "N D1", "N D2", "N Banzo 2", "V Banzo 2", "M Banzo 2"] and barras(calc)[-1] == ("Banzo 2", calc.pilar.currentText())
    p = calc.dados()
    assert p.banzo_acaba and p.diagonais[-1].angulo == pytest.approx(78.6) and p.diagonais[-1].n == p.n_banzo and p.diagonais[-1].barra.aco == p.pilar.aco
    assert calc.atualizar_previa(), calc.erro.text()
    # o perfil dela acompanha o do banzo, e as barras novas ficam antes do cortante e do momento
    calc.pilar.setCurrentText('L 4" × 3/8"')
    assert barras(calc)[-1] == ("Banzo 2", 'L 4" × 3/8"') and calc.dados().diagonais[-1].barra.secao.nome == 'L 4" × 3/8"'
    calc.casos.item(0, 4).setText("0,5")
    calc.acrescentar_barra()
    assert colunas(calc) == ["Caso", "N D1", "N D2", "N Banzo 2", "N D3", "V Banzo 2", "M Banzo 2"] and calc.casos.item(0, 5).text() == "0,5"
    assert barras(calc)[-1][1] == barras(calc)[1][1]
    calc.barras.setCurrentCell(2, 0)
    calc.tirar_barra()                                      # a própria metade: o banzo volta a passar inteiro
    assert not calc.banzo_acaba.isChecked() and colunas(calc) == ["Caso", "N D1", "N D2", "N D3"] and calc.casos.item(0, 1).text() == "7"
    calc.banzo_acaba.setChecked(True)
    calc.banzo.setCurrentIndex(calc.banzo.findData("I"))    # o banzo de uma peça só passa inteiro
    assert not visivel() and not calc.dados().banzo_acaba and colunas(calc) == ["Caso", "N D1", "N D2", "N D3"]


def test_tubos_na_alma_nao_mudam_o_banzo(calc):
    """A troca das cantoneiras por tubos passa por todas as barras da alma, e só por elas."""
    calc.banzo.setCurrentIndex(calc.banzo.findData("L"))
    calc.banzo_acaba.setChecked(True)
    calc.barras.cellWidget(0, 4).setCurrentText("1 TC")
    formas = [d.barra.secao.forma for d in calc.dados().diagonais]
    assert formas == ["TC", "TC", "L"] and calc.atualizar_previa(), calc.erro.text()


@pytest.mark.parametrize("dados", ({"alma": (-5.71,)}, {"alma": (40.0, -5.71, -51.42), "da_alma": TC}))
def test_abre_calcula_e_devolve_o_mesmo(calc, dados):
    casos = (-60.0, *([8.0] * len(dados["alma"])), 2.0, 0.5)
    p = no(casos, outra=78.58, **dados)
    calc.abrir_dados(p, 1.0, 1.0)
    q = calc.dados()
    assert q.banzo_acaba and q.casos["ELU"] == pytest.approx(casos) and [d.n for d in q.diagonais] == [d.n for d in p.diagonais] and q.n_banzo == p.n_banzo
    assert {k: v for k, v in gd.guardar(q).items() if k not in ("pilar", "solda_mesa")} == {k: v for k, v in gd.guardar(p).items() if k not in ("pilar", "solda_mesa")}
    if len(dados["alma"]) == 1:
        calc.elemento.setValue(calc.elemento.maximum())
        assert calc.calcular(), calc.erro.text()
        assert "D-4460" in calc.nota.text() and "D-3233" not in calc.nota.text()


def test_a_outra_metade_e_a_que_a_tela_pos(calc):
    """Uma barra da alma com ângulo maior não toma o lugar dela: a tela acusa, e desmarcar tira a certa. Sobra sempre uma barra da alma."""
    calc.banzo.setCurrentIndex(calc.banzo.findData("L"))
    calc.banzo_acaba.setChecked(True)
    calc.barras.item(0, 2).setText("85")
    assert calc.metade_do_banzo() == "Banzo 2" and not calc.atualizar_previa() and "«D1» fica entre as duas metades" in calc.erro.text()
    calc.pilar.setCurrentText('L 4" × 3/8"')
    assert barras(calc)[0][1] != 'L 4" × 3/8"' and barras(calc)[-1] == ("Banzo 2", 'L 4" × 3/8"')
    calc.barras.setCurrentCell(0, 0)
    calc.tirar_barra()
    calc.barras.setCurrentCell(0, 0)
    calc.tirar_barra()
    assert [n for n, _p in barras(calc)] == ["D2", "Banzo 2"] and calc.atualizar_previa(), calc.erro.text()
    calc.banzo_acaba.setChecked(False)
    assert [n for n, _p in barras(calc)] == ["D2"] and colunas(calc) == ["Caso", "N D2"]


def test_campo_da_carga_da_outra_metade(calc):
    """Tab leva da normal da última barra ao cortante e ao momento dela, com as unidades de cada um."""
    calc.abrir_dados(no((-60.0, 8.0, 2.0, 0.5)), 1.0, 1.0)
    e = calc.editor_de_cargas
    e.barra, e.esforco = "D1", "N"
    assert e._seguinte(1) == ("B2", "Vz") and [e._coluna("B2", q) for q in ("N", "Vz", "My")] == [1, 3, 4]  # noqa: SLF001
    e.barra, e.esforco = e._seguinte(1)  # noqa: SLF001
    assert e._unidade()[0] == "forca"  # noqa: SLF001
    e.barra, e.esforco = e._seguinte(1)  # noqa: SLF001
    assert (e.barra, e.esforco) == ("B2", "My") and e._unidade()[0] == "momento" and e._seguinte(1) == ("B2", "N")  # noqa: SLF001


def test_da_lista_ao_3d(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    g = tesoura()
    e = g.e
    e.nos_metalicos += [nm.NoMetalico(ponto=(x, 0.0, z), vinculo=nm.ENGASTADO) for x in (20.0, 32.0) for z in (6.0, 6.5)]
    x = a_cumeeira(g)
    e.nos_metalicos.append(nm.NoMetalico(ponto=x.ponto, cargas=[nm.CargaNoNo(fz=10.0)]))
    j.definir_projeto(g.projeto)
    aberta = j.ligacoes.criar([x])
    calc, [y] = aberta.calc, e.ligacoes_projeto
    assert y.origem == lgp.DO_PORTICO and y.entrada["banzo_acaba"] and aberta.entrada() == y.entrada and not aberta.mudada
    n = len(x.barras)
    assert calc.banzo_acaba.isChecked() and not calc.banzo_acaba.isEnabled() and all(len(c) == n + 2 for c in y.entrada["casos"].values())
    calc.elemento.setValue(calc.elemento.maximum())
    assert calc.calcular(), calc.erro.text()
    aberta.importar()
    assert len(e.chapas_metalicas) == 1 and len(e.parafusos_metalicos) == 3
    j.ligacoes.fechar()
