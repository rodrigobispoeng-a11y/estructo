"""P.12b3: muro de arrimo isolado da calculadora pelo motor do muro do modelo (MuroCalc).

Oráculo [C] à mão, o do trecho T1 do MuroCalc refeito no `test_muro_p6c8a` (H = 3,0; t = 0,20; h = 0,30; B = 2,0;
a = 0,30; γc = 25; aterro γ = 18, φ' = 30°, c' = 0, q = 10 kPa, Rankine, sem água, drenagem eficaz; φ' da base 30°,
atrito tg 20°; σadm = 200 kPa):
- ΣV = 15 + 13,5 + 72,9 = 101,4 kN/m; M_estab = 15 + 5,4 + 91,125 = 111,525 kN·m/m;
- Ka = 1/3: Eh solo ½·(1/3)·18·3² = 27 (a 1,0 m), sobrecarga (1/3)·10·3 = 10 (a 1,5 m): ΣEh = 37; M_tomb = 42;
- FS_tomb = 111,525/42 = 2,655; FS_desl = 101,4·tg 20°/37 = 0,99747 (não atende 1,5);
- e/B sem a sobrecarga = (1 − 69,525/101,4)/2 = 0,157175.
NA acima do fundo 1,5 m: cota absoluta −3,0 + 1,5 = −1,5 (topo na cota 0), a mesma do teste do NA do P.6c8a.
"""
import math

import pytest

from estructo.fundacoes.muros import calculadora as cm
from estructo.fundacoes.muros import estabilidade as es
from estructo.modelo import Criterio


def _t1(**k):
    return cm.DadosMuroIsolado(tensao_admissivel=200.0, **k)


def test_oraculo_t1_a_mao():
    assert 111.525 / 42.0 == pytest.approx(2.65536, abs=1e-5)
    assert 101.4 * math.tan(math.radians(20.0)) / 37.0 == pytest.approx(0.99747, abs=1e-5)
    assert (1 - 69.525 / 101.4) / 2 == pytest.approx(0.157175, abs=1e-6)


def test_calculadora_da_o_t1_do_murocalc():
    _ed, _p, m, r = cm.calcular(_t1())
    assert r.erro is None and not m.integrado
    tomb, desl, exc, ten = r.estabilidade.etapas[0].checks
    assert tomb["valor"] == pytest.approx(111.525 / 42.0, rel=1e-9) and tomb["estado"] == es.ATENDE
    assert desl["valor"] == pytest.approx(101.4 * math.tan(math.radians(20.0)) / 37.0, rel=1e-9)
    assert desl["estado"] == es.NAO_ATENDE
    assert exc["valor"] == pytest.approx(0.157175, abs=1e-6)
    assert ten["limite"] == 200.0
    assert r.dimensionamento.arranjo is not None


def test_criterios_do_projeto_valem_na_calculadora():
    *_x, r = cm.calcular(_t1(), [Criterio("muros_fs_tombamento", 3.0)])
    tomb = r.estabilidade.etapas[0].checks[0]
    assert (tomb["limite"], tomb["estado"]) == (3.0, es.NAO_ATENDE)


def test_nivel_dagua_acima_do_fundo_vira_cota_absoluta():
    ed, _p, _m = cm.modelo(_t1(na_acima_do_fundo=1.5))
    assert ed.empuxo.nivel_agua == pytest.approx(-1.5)
    ed, _p, _m = cm.modelo(_t1())
    assert ed.empuxo.nivel_agua is None


def test_sem_sigma_o_motor_recusa_com_o_motivo():
    """O motor do muro exige σadm e φ' da base (como o MuroCalc): sem eles não há cálculo, nunca um zero em silêncio."""
    *_x, r = cm.calcular(cm.DadosMuroIsolado(tensao_admissivel=None))
    assert r.erro is not None and "tensão admissível" in r.erro


@pytest.mark.parametrize("campo, valor, msg", [
    ("altura", 0.0, "altura"), ("altura_base", 3.5, "menor que H"), ("ponta", 1.9, "caber na base"),
    ("na_acima_do_fundo", -1.0, "negativo"), ("metodo", "Outro", "método")])
def test_dados_invalidos_sao_recusados(campo, valor, msg):
    with pytest.raises(ValueError, match=msg):
        cm.modelo(cm.DadosMuroIsolado(**{campo: valor}))


def test_nada_entra_no_projeto_e_l_ext():
    ed, _p, m = cm.modelo(cm.DadosMuroIsolado(tipologia="L-EXT", ponta=1.8))
    assert ed.nome == "Calculadora" and m.tipologia == "L-EXT"


# ------------------------------------------------------------------------------------------------- tela


def test_tela_calcula_o_t1_e_converte_unidades(qtbot):
    """Na tela (tf/m², tf/m³, graus), os padrões dão o mesmo T1: a conversão de unidades só na borda (a tela arredonda
    a 3 casas em tf/m² e 4 em tf/m³: diferença abaixo de 0,1 %)."""
    from estructo_ui.ferramenta_isolada import ATUALIZADO, DESATUALIZADO
    from estructo_ui.janelas.calculadora_muro import CalculadoraMuro
    c = CalculadoraMuro()
    qtbot.addWidget(c)
    d = c.dados()
    assert d.gama == pytest.approx(18.0, rel=1e-3) and d.phi == pytest.approx(math.radians(30.0))
    assert d.sobrecarga == pytest.approx(10.0, rel=1e-3) and d.tensao_admissivel == pytest.approx(200.0, rel=1e-3)
    tomb = c.resultado.estabilidade.etapas[0].checks[0]
    assert tomb["valor"] == pytest.approx(111.525 / 42.0, rel=1e-3)
    assert c.estado.estado == ATUALIZADO and c.calculo.tabela.rowCount() > 4
    c.H.setValue(3.5)
    assert c.estado.estado == DESATUALIZADO
    assert c.calcular() and c.estado.estado == ATUALIZADO


def test_tela_recusa_geometria_invalida(qtbot):
    from estructo_ui.ferramenta_isolada import FALHA
    from estructo_ui.janelas.calculadora_muro import CalculadoraMuro
    c = CalculadoraMuro()
    qtbot.addWidget(c)
    c.a.setValue(1.9)
    assert not c.calcular() and c.estado.estado == FALHA and "caber na base" in c.erro.text()


def test_editor_recebe_o_arranjo_do_calculo(qtbot):
    from estructo_ui.janelas.calculadora_muro import CalculadoraMuro
    c = CalculadoraMuro()
    qtbot.addWidget(c)
    j = c.abrir_editor()
    assert j is not None and "calculadora" in j.windowTitle()
    assert j.dados_atuais.arranjo == c.resultado.dimensionamento.arranjo
    j.close()


def test_botao_da_calculadora_liberado(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.muro")
    j.registro.executar("calculadora.muro")
    assert j._calculadora_muro.resultado is not None
    j._calculadora_muro.close()
