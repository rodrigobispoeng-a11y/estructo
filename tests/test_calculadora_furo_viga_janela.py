"""P.12e2: janela da calculadora de furo em viga. O cálculo é o do núcleo (oráculos em
test_calculadora_furo_viga_p12e2.py); aqui se confere a ligação: botão, unidades, figura viva e exportação."""
from __future__ import annotations

import pytest

from estructo import unidades as un


@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_furo_viga import CalculadoraFuroViga
    c = CalculadoraFuroViga()
    qtbot.addWidget(c)
    return c


def test_botao_abre_a_calculadora(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.furo_viga")
    j.registro.executar("calculadora.furo_viga")
    qtbot.waitUntil(lambda: j._calculadora_furo_viga.resultado is not None, timeout=60000)
    qtbot.addWidget(j._calculadora_furo_viga)
    assert j._calculadora_furo_viga.resultado.ok


def test_campos_chegam_ao_calculo_nas_unidades_internas(calc):
    calc.cobrimento.setValue(2.5)
    calc.md_max.setValue(un.de_interna(55.275, "momento", calc.u_momento))
    calc.vd.setValue(un.de_interna(23.0, "forca", calc.u_forca))
    assert calc.estado.estado == "desatualizado" and calc.croqui.resultado is None
    assert calc.calcular()
    assert calc.resultado.armadura.as_tracionado == pytest.approx(4.686, abs=0.005)     # tf·m com 3 casas
    assert calc.pecas.item(1, 1).text() == "3 ø10" and calc.pecas.item(1, 2).text() == "C = 106 cm"
    assert calc.croqui.resultado is calc.resultado


def test_circular_usa_o_diametro_e_vizinho_so_com_a_caixa(calc):
    calc.forma.definir_valor(True)
    calc.largura.setValue(10.0)
    assert not calc.altura.isEnabled() and calc.dados().altura_efetiva == pytest.approx(0.10)
    assert calc.dados().dist_furo is None
    calc.tem_vizinho.setChecked(True)
    assert calc.dados().dist_furo == pytest.approx(1.0)


def test_furo_na_face_nao_atende_e_dado_invalido_falha(calc):
    calc.topo.setValue(2.0)
    calc.calcular()
    assert calc.estado.nao_atende and calc.verificacoes.item(0, 2).text() == "Não atende"
    calc.topo.setValue(45.0)
    assert not calc.calcular() and calc.estado.estado == "falha" and calc.resultado is None


def test_exporta_dxf_e_memorial(calc, tmp_path):
    [dxf] = calc.exportador.exportar_dxf(str(tmp_path / "furo.dxf"))
    pdf = calc.exportador.exportar_pdf(str(tmp_path / "furo"))
    assert open(dxf, encoding="utf-8", errors="ignore").read(1) and open(pdf, "rb").read(5) == b"%PDF-"
