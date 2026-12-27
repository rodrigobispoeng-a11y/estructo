"""REV (26/12/2026), fundações: entrada na unidade da tela na calculadora de bloco e na sapata corrida e detalhe do bloco de
abertura. Conversões à mão com 1 tf = 9,80665 kN."""
from __future__ import annotations

import pytest

from estructo import unidades as un

TF = 9.80665


@pytest.fixture
def em_si():
    un.definir_apresentacao(un.tabela_de_unidades("SI"))
    yield
    un.definir_apresentacao()


def test_calculadora_de_bloco_entra_em_tf_e_calcula_em_kn(qtbot):
    from estructo_ui.blocos.calculadora import CalculadoraBloco
    c = CalculadoraBloco()
    qtbot.addWidget(c)
    assert [c.tabela.horizontalHeaderItem(j).text() for j in range(3)] == ["N\n(tf)", "Mx\n(tf·m)", "My\n(tf·m)"]
    assert c.tabela.item(0, 0).text() == "110" and c.adm_c.suffix() == " tf" and c.adm_c.value() == pytest.approx(90)
    c.tabela.item(0, 0).setText("100,5")
    c.tabela.item(0, 2).setText("2")
    c.adm_c.setValue(80.0)
    g = next(x for x in c.casos() if x.nome == "G").esforcos["P1"]
    assert (g.N, g.My) == (pytest.approx(100.5 * TF), pytest.approx(2 * TF))
    estaca = c.bloco().estacas[0]
    assert (estaca.adm_compressao, estaca.adm_tracao) == (pytest.approx(80 * TF), pytest.approx(15 * TF))
    c.adm_t.setValue(0.0)                                    # zero: sem verificação
    assert c.bloco().estacas[0].adm_tracao is None


def test_calculadora_de_bloco_no_sistema_internacional(qtbot, em_si):
    """Mostra kN com duas casas e, sem ninguém mexer, calcula com o valor exato de abertura."""
    from estructo_ui.blocos.calculadora import CalculadoraBloco
    c = CalculadoraBloco()
    qtbot.addWidget(c)
    assert c.tabela.horizontalHeaderItem(0).text() == "N\n(kN)" and c.tabela.item(0, 0).text() == "1078,73"
    assert c.casos()[0].esforcos["P1"].N == 110 * TF and c.bloco().estacas[0].adm_compressao == 90 * TF
    c.tabela.item(0, 0).setText("1100")
    assert c.casos()[0].esforcos["P1"].N == 1100.0


def test_bloco_de_abertura_exporta_o_detalhe(qtbot):
    """Abria com o vento tracionando o pilar, e o Exportar recusava o próprio exemplo da tela."""
    from estructo_ui.blocos.calculadora import CalculadoraBloco
    c = CalculadoraBloco()
    qtbot.addWidget(c)
    assert len(c.documentos_do_detalhe()) == 1


def test_sapata_corrida_entra_na_unidade_da_tela(qtbot):
    from estructo_ui.sapatas.lancamento import DialogoCorrida
    d = DialogoCorrida()
    qtbot.addWidget(d)
    assert (d.q.suffix(), d.sigma.suffix()) == (" tf/m", " tf/m²")
    d.q.setValue(12.0)
    d.sigma.setValue(25.0)
    v = d.valores()
    assert (v["carga_linear"], v["tensao_admissivel"]) == (pytest.approx(12 * TF), pytest.approx(25 * TF))
    # reaberta com o último lançamento, devolve o valor inteiro, sem o arredondamento de duas casas
    e = DialogoCorrida({**v, "carga_linear": 123.4567, "tensao_admissivel": 187.0})
    qtbot.addWidget(e)
    assert (e.valores()["carga_linear"], e.valores()["tensao_admissivel"]) == (123.4567, 187.0)
