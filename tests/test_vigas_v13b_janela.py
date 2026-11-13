"""V.13b: janela da calculadora de viga (menu Calculadora, D-289). O cálculo é o de `calculadora.calcular` (V.13a,
com oráculos próprios); aqui se confere a ligação: o botão abre a janela, os campos chegam ao núcleo em kN e m e o
resultado aparece."""
from __future__ import annotations

import pytest

from estructo import unidades as u
from estructo.vigas import calculadora as calc
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    return j


def test_botao_da_calculadora_abre_a_janela(janela):
    janela.registro.executar("calculadora.viga")
    calc_viga = janela.findChild(JanelaCalculadoraViga, "janelaCalculadoraViga")
    assert calc_viga is not None and calc_viga.isVisible()
    janela.registro.executar("calculadora.viga")                    # uma janela só
    assert len(janela.findChildren(JanelaCalculadoraViga)) == 1


def test_campos_em_tf_chegam_em_kn_e_o_resultado_bate_com_o_nucleo(qtbot):
    j = JanelaCalculadoraViga(perfil="TQS")
    qtbot.addWidget(j)
    j.md.definir_valor(140.0)                                       # kN·m interno
    j.vd.definir_valor(100.0)
    j.cobrimento.definir_valor(0.017)
    j.fck.setCurrentIndex(0)                                        # C20
    j.recalcular()
    d = j.dados()
    assert (d.bw, d.h, d.fck, d.md, d.vd) == (0.20, 0.50, 20.0, 140.0, 100.0)
    assert j.md.unidade == u.unidade_de_apresentacao("momento", "TQS") == "tf·m"
    esperado = calc.calcular(d)
    assert j.resultado.flexao.as_calc == pytest.approx(esperado.flexao.as_calc)
    assert j.resultado.arranjo.texto() == "5 Ø16"
    assert "5 Ø16" in j.saida.toPlainText() and "Estribos" in j.saida.toPlainText()


def test_campo_invalido_e_erro_de_arranjo_aparecem_sem_quebrar(qtbot):
    j = JanelaCalculadoraViga(perfil="TQS")
    qtbot.addWidget(j)
    j.bw.definir_valor(None)
    j.recalcular()
    assert j.resultado is None and "Corrija" in j.saida.toPlainText()
    j.bw.definir_valor(0.10)
    j.phi.setCurrentIndex(j.phi.findData("25"))                   # 2 Ø25 não cabem em 10 cm
    j.recalcular()
    assert j.resultado is None and "Não cabem" in j.saida.toPlainText()
