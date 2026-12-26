"""Revisão das telas (26/12/2026): as calculadoras mostram o que calcularam e só gravam o que foi editado. Oráculo: o próprio resultado do
cálculo e as medidas de entrada."""
from __future__ import annotations

import re

import pytest

from estructo.modelo import modelos_reservatorio as mr
from estructo.vigas import cortante as ct


@pytest.fixture
def viga(qtbot):
    from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga
    j = JanelaCalculadoraViga()
    qtbot.addWidget(j)
    return j


def test_viga_modelo_ii_libera_o_angulo(viga):
    assert not viga.theta.isEnabled()
    viga.modelo.setCurrentIndex(viga.modelo.findData(ct.MODELO_II))
    assert viga.theta.isEnabled()
    viga.theta.definir_valor(35.0)
    assert viga.dados().theta == 35.0
    viga.modelo.setCurrentIndex(viga.modelo.findData(ct.MODELO_I))
    assert not viga.theta.isEnabled()


def test_viga_o_sinal_da_fissura_e_o_do_resultado(viga):
    viga.com_fissuracao.setChecked(True)
    for m_freq in (60.0, 139.0):
        viga.m_freq.definir_valor(m_freq)
        viga.recalcular()
        f = viga.resultado.fissuracao
        assert f.fissurada
        sinal = re.search(r"wk = [\d,]+ mm (.) ", viga.saida.toPlainText()).group(1)
        assert sinal == ("≤" if f.ok else ">")
    assert not f.ok                                          # o segundo caso passa do limite


def test_reservatorio_guarda_o_vao_e_o_lencol_que_nao_mudaram(qtbot):
    from estructo_ui.janelas.calculadora_reservatorio import CalculadoraReservatorio
    c = CalculadoraReservatorio(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    d = mr.modelo("Enterrado, 1 célula")
    d.vaos_x, d.vaos_y, d.profundidade_lencol = [3.125, 2.875], [4.333], 1.275
    c._carregar(d)
    assert (c.dados().vaos_x, c.dados().vaos_y, c.dados().profundidade_lencol) == ([3.125, 2.875], [4.333], 1.275)
    c.vaos_x.campos[0].setValue(3.5)
    c.lencol.setValue(2.0)
    assert (c.dados().vaos_x, c.dados().profundidade_lencol) == ([3.5, 2.875], 2.0)


@pytest.mark.parametrize("modulo, classe, nucleo, tabela", [
    ("calculadora_escada", "CalculadoraEscada", "ec.calcular", "tabela"),
    ("calculadora_chumbamento", "CalculadoraChumbamento", "ch.calcular", "tabela"),
    ("calculadora_laje", "CalculadoraLaje", "_resolver_e_desenhar", "tabela"),
    ("calculadora_estaca", "CalculadoraEstaca", "_calcular_e_armar", "tabela"),
])
def test_falha_nao_deixa_o_resultado_anterior_na_tela(qtbot, monkeypatch, modulo, classe, nucleo, tabela):
    m = __import__(f"estructo_ui.janelas.{modulo}", fromlist=[classe])
    j = getattr(m, classe)()
    qtbot.addWidget(j)
    assert j.resultado is not None and getattr(j, tabela).rowCount()

    def falha(*_a, **_k):
        raise ValueError("dado fora do intervalo")
    alvo, _, nome = nucleo.rpartition(".")
    monkeypatch.setattr(getattr(m, alvo) if alvo else m, nome, falha)
    assert not j.calcular()
    assert j.resultado is None and getattr(j, tabela).rowCount() == 0 and j.resumo.text() == ""
