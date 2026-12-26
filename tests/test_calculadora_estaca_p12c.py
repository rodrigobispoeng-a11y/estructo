"""P.12c-estaca: estaca isolada da calculadora pelo motor do FundaCalc (Q.9g2).

Oráculo [C] à mão do FundaCalc (`tests/fundacalc/test_calculo.py`, exemplo do cabeçalho), hélice Ø 40 cm, ponta a 5 m,
argila arenosa (0–3 m) sobre areia argilosa, SPT 4, 6, 8, 12, 15, 20, 25, 30:
- Aoki-Velloso (F2 = 4): Σ rl·Δl = 2,1·(4 + 6 + 8) + 4,5·(12 + 15) = 159,3 kPa·m → Rl = π·0,4·159,3 = 200,18 kN;
- Décourt-Quaresma: Nl = 6 → rl = 10·(6/3 + 1) = 30 kPa → Rl = 30·π·0,4·5 = 188,50 kN; Rp = 236,25 kN, limitada pela
  NBR 6122:2022 (8.2.1.2, hélice) a Rp ≤ Rl = 188,50 kN; Padm = mín((188,50 + 188,50)/2; 188,50/4 + 188,50/1,3) =
  mín(188,50; 192,12) = 188,50 kN (governa a geotecnia).
"""
import math

import pytest

from estructo.fundacoes.estacas import calculadora as ce


def test_oraculo_a_mao():
    assert math.pi * 0.4 * (2.1 * 18 + 4.5 * 27) == pytest.approx(200.18, abs=0.01)
    assert 30 * math.pi * 0.4 * 5 == pytest.approx(188.50, abs=0.01)
    assert min(377.0 / 2, 188.5 / 4 + 188.5 / 1.3) == pytest.approx(188.50, abs=0.01)


def test_exemplo_do_fundacalc_pela_calculadora():
    r = ce.calcular(ce.DadosEstacaIsolada())
    assert r.aoki.Rl == pytest.approx(200.18, abs=0.01)
    assert r.decourt.padm == pytest.approx(188.50, abs=0.01)
    assert r.padm_final == pytest.approx(188.50, abs=0.01) and "Décourt" in r.governante


def test_carga_de_projeto_da_taxa():
    r = ce.calcular(ce.DadosEstacaIsolada(carga_projeto=150.0))
    assert r.taxa == pytest.approx(150.0 / 188.4955592, rel=1e-6) and r.atende


@pytest.mark.parametrize("campo, valor, msg", [
    ("tipo", "outra", "desconhecido"), ("diametro", 0.0, "diâmetro"), ("ponta", 0.0, "abaixo do topo"),
    ("ponta", 12.0, "sondagem"), ("spt", [], "SPT")])
def test_dados_invalidos(campo, valor, msg):
    with pytest.raises(ValueError, match=msg):
        ce.calcular(ce.DadosEstacaIsolada(**{campo: valor}))


# ------------------------------------------------------------------------------------------------- tela


def test_tela_calcula_o_exemplo(qtbot):
    from estructo_ui.ferramenta_isolada import ATUALIZADO, DESATUALIZADO
    from estructo_ui.janelas.calculadora_estaca import CalculadoraEstaca
    c = CalculadoraEstaca()
    qtbot.addWidget(c)
    assert c.estado.estado == ATUALIZADO
    assert c.resultado.padm_final == pytest.approx(188.50, abs=0.01)
    assert c.tabela.rowCount() >= 3
    c.ponta.setValue(6.0)
    assert c.estado.estado == DESATUALIZADO
    assert c.calcular() and c.resultado.padm_final > 188.50


def test_tela_recusa_spt_invalido(qtbot):
    from estructo_ui.ferramenta_isolada import FALHA
    from estructo_ui.janelas.calculadora_estaca import CalculadoraEstaca
    c = CalculadoraEstaca()
    qtbot.addWidget(c)
    c.spt.item(0, 1).setText("x")
    assert not c.calcular() and c.estado.estado == FALHA and "linha 1" in c.erro.text()


def test_botao_da_calculadora_liberado(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.estaca")
    j.registro.executar("calculadora.estaca")
    qtbot.waitUntil(lambda: j._calculadora_estaca.resultado is not None, timeout=60000)  # JA.6: calcula logo após abrir
    assert j._calculadora_estaca.resultado is not None
    j._calculadora_estaca.close()


# ------------------------------------------------------------------------------------------------- armadura e detalhe


def test_armadura_minima_e_detalhe_pelo_fundacalc():
    """A armadura vem do FundaCalc (armadura mínima que atende, com os oráculos dele em tests/fundacalc); aqui só a
    ligação: o arranjo atende às verificações do próprio app e o detalhe tem as posições dele."""
    r = ce.calcular(ce.DadosEstacaIsolada(carga_projeto=150.0))
    ra = ce.armar(r, 150.0)
    assert ra.ok and ra.fz == pytest.approx(150.0)
    assert ra.as_cm2 + 1e-9 >= ra.as_necessaria
    doc = ce.documento(r, ra)
    assert any(o.ferro is not None for o in doc.objetos)


def test_pre_moldada_sem_detalhe():
    r = ce.calcular(ce.DadosEstacaIsolada(tipo="pm_circular", diametro=0.30))
    with pytest.raises(ValueError, match="fabricante"):
        ce.armar(r)


def test_tela_armadura_e_detalhe(qtbot):
    from estructo_ui.janelas.calculadora_estaca import CalculadoraEstaca
    c = CalculadoraEstaca()
    qtbot.addWidget(c)
    assert c.armacao is not None and c.armacao.ok and c.verificacoes.rowCount() > 0 and c.documento is not None
    c.tipo.setCurrentIndex(c.tipo.findData("pm_circular"))
    c.diametro.setValue(0.30)
    assert c.calcular() and c.armacao is None and "fabricante" in c.armadura_info.text()
