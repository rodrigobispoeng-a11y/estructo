"""P.12e4: janela da calculadora de molas. O cálculo é do domínio (oráculos em test_molas_fundacao_p12e4.py)."""
from __future__ import annotations

import pytest


@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_molas import CalculadoraMolas
    c = CalculadoraMolas()
    qtbot.addWidget(c)
    return c


def test_botao_abre_a_calculadora(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.molas")
    j.registro.executar("calculadora.molas")
    qtbot.waitUntil(lambda: j._calculadora_molas.resultado is not None, timeout=60000)
    qtbot.addWidget(j._calculadora_molas)


def test_sapata_na_unidade_da_tela(calc):
    """Winkler do exemplo, à mão: 9480 tf/m, 3160 e 1777,5 tf·m/rad."""
    assert calc.tabela.item(0, 2).text() == "9.480 tf/m"
    assert calc.tabela.item(3, 2).text() == "3.160 tf·m/rad"
    assert calc.secoes["Bloco"].isHidden() and not calc.secoes["Sapata"].isHidden()
    assert calc.exportador.botao_dxf.isHidden()


def test_bloco_troca_os_campos_e_so_calcula_no_botao(calc):
    antes = calc.resultado
    calc.tipo.definir_valor("bloco")
    calc._entrada_mudou()
    calc.n_estacas.definir_valor(4)
    calc._entrada_mudou()
    assert calc.croqui.dados.n_estacas == 4 and calc.resultado is antes and calc.estado.estado == "desatualizado"
    assert calc.secoes["Sapata"].isHidden() and calc.calcular()
    assert len(calc.resultado.molas) == 2 and "Mindlin" in calc.modelos.text()


def test_sondagem_editada_muda_a_mola_e_celula_ruim_falha(calc):
    kz = calc.resultado.molas[1].kz
    for i in range(calc.spt.rowCount()):
        calc.spt.item(i, 1).setText("2")
    assert calc.calcular() and calc.resultado.molas[1].kz < kz
    calc.spt.item(0, 1).setText("abc")
    assert not calc.calcular() and calc.estado.estado == "falha" and calc.tabela.rowCount() == 0


def test_memorial_pdf(calc, tmp_path):
    assert open(calc.exportador.exportar_pdf(str(tmp_path / "molas")), "rb").read(5) == b"%PDF-"
