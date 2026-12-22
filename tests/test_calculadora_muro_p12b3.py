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
    qtbot.waitUntil(lambda: j._calculadora_muro.resultado is not None, timeout=60000)  # JA.6: calcula logo após abrir
    assert j._calculadora_muro.resultado is not None
    j._calculadora_muro.close()


# ------------------------------------------------------------------------- P.12b7: etapas construtivas e camadas
# Oráculos à mão (Rankine no plano vertical pela ponta do talão; concreto 25 kN/m³; atrito na base tg(2φ'/3), hipótese
# k1 = 2/3 do MuroCalc, `fs_deslizamento`, já conferida nos testes do motor). Muro padrão: H = 3,0, h = 0,30, B = 2,0,
# a = 0,30, t = 0,20; talão de 0,50 a 2,00 m (1,50 m). Pesos por metro: base 2,0·0,30·25 = 15 kN (x = 1,00); fuste
# 0,20·2,70·25 = 13,5 kN (x = 0,40). Sem sobrecarga.
#
# 1. Etapa «Aterro parcial», 1,50 m acima do topo da base (1,80 m até o fundo), γ = 18, φ' = 30° (Ka = 1/3):
#    Ea = ½·⅓·18·1,8² = 9,72 kN/m em 1,8/3 = 0,60 m → Mtomb = 5,832. Solo sobre o talão 1,5·1,5·18 = 40,5 kN
#    (x = 1,25). Mres = 15·1,00 + 13,5·0,40 + 40,5·1,25 = 71,025 → FS tomb = 12,1785.
#    N = 69 kN; FS desl = 69·tg 20°/9,72 = 2,5837.
# 2. Duas camadas na obra pronta (2,70 m): 1,20 m com γ = 16, φ' = 30° (Ka1 = 1/3); 1,50 m com γ = 20, φ' = 35°
#    (Ka2 = tg² 27,5° = 0,270990), a última descendo até o fundo da base (1,80 m). σ'v: 0; 19,2 (z = 1,2); 55,2 (z = 3).
#    Camada 1: 0 → 6,4; E1 = 3,84 em 1,8 + 0,4 = 2,2 m → 8,448. Camada 2: 19,2·Ka2 = 5,20301 → 55,2·Ka2 = 14,95865;
#    E2 = 18,14549; momento no fundo L²·(σpé/6 + σtopo/3) = 3,24·4,227445 = 13,69692. Mtomb = 22,14492.
#    Solo sobre o talão (19,2 + 30)·1,5 = 73,8 kN (x = 1,25): Mres = 15 + 5,4 + 92,25 = 112,65 → FS tomb = 5,08695.
#    N = 102,3; FS desl = 102,3·tg 20°/21,98549 = 1,69358.

def _check(r, etapa, nome):
    et = next(e for e in r.estabilidade.etapas if e.etapa == etapa)
    return next(c for c in et.checks if c["verificacao"] == nome)["valor"]


def test_etapa_parcial_contra_calculo_manual():
    d = cm.DadosMuroIsolado(tensao_admissivel=200.0, sobrecarga=0.0,
                            etapas=[cm.EtapaIsolada("Aterro parcial", 1.5, 0.0, situacao="Transitória"),
                                    cm.EtapaIsolada("Obra pronta", 2.7, 10.0)])
    r = cm.calcular(d)[3]
    assert r.erro is None
    assert [e.etapa for e in r.estabilidade.etapas] == ["Aterro parcial", "Obra pronta"]
    assert [e.etapa for e in r.dimensionamento.etapas] == ["Aterro parcial", "Obra pronta"]
    assert _check(r, "Aterro parcial", "FS tombamento") == pytest.approx(71.025 / 5.832, rel=1e-4)
    assert _check(r, "Aterro parcial", "FS deslizamento") == pytest.approx(
        69.0 * math.tan(math.radians(20.0)) / 9.72, rel=1e-4)


def test_duas_camadas_contra_calculo_manual():
    ka2 = math.tan(math.radians(27.5)) ** 2
    assert ka2 == pytest.approx(0.270990, rel=1e-5)
    e2 = (19.2 + 55.2) * ka2 / 2 * 1.8
    m2 = 1.8 ** 2 * (55.2 * ka2 / 6 + 19.2 * ka2 / 3)
    d = cm.DadosMuroIsolado(tensao_admissivel=200.0, sobrecarga=0.0,
                            camadas=[cm.CamadaAterro(1.2, 16.0, math.radians(30.0)),
                                     cm.CamadaAterro(1.5, 20.0, math.radians(35.0))])
    r = cm.calcular(d)[3]
    assert r.erro is None
    assert _check(r, "Única", "FS tombamento") == pytest.approx(112.65 / (8.448 + m2), rel=1e-4)
    assert _check(r, "Única", "FS deslizamento") == pytest.approx(
        102.3 * math.tan(math.radians(20.0)) / (3.84 + e2), rel=1e-4)


def test_etapa_na_medido_do_fundo():
    d = cm.DadosMuroIsolado(etapas=[cm.EtapaIsolada("Cheia", na_acima_do_fundo=1.0)])
    _ed, _pav, m = cm.modelo(d)
    assert m.etapas[0].nivel_agua == pytest.approx(-2.0)


@pytest.mark.parametrize("kw, msg", [
    (dict(etapas=[cm.EtapaIsolada("A", 5.0)]), "altura do aterro"),
    (dict(etapas=[cm.EtapaIsolada("A"), cm.EtapaIsolada("A")]), "repetem"),
    (dict(etapas=[cm.EtapaIsolada("A", situacao="Rara")]), "situação"),
    (dict(camadas=[cm.CamadaAterro(3.0, 18.0, math.radians(30.0))]), "soma das camadas"),
    (dict(camadas=[cm.CamadaAterro(1.0, 18.0, 0.0)]), "coesão")])
def test_etapas_e_camadas_invalidas(kw, msg):
    with pytest.raises(ValueError, match=msg):
        cm.modelo(cm.DadosMuroIsolado(**kw))


def test_tela_etapas_e_camadas(qtbot):
    from estructo_ui.ferramenta_isolada import ATUALIZADO, DESATUALIZADO, FALHA
    from estructo_ui.janelas.calculadora_muro import CalculadoraMuro
    c = CalculadoraMuro()
    qtbot.addWidget(c)
    c.q.setValue(0.0)
    c._linha_etapa(nome="Aterro parcial", aterro=1.5, q=0.0, situacao="Transitória")
    c._linha_etapa(nome="Obra pronta", aterro=2.7)
    assert c.estado.estado == DESATUALIZADO
    d = c.dados()
    assert [e.nome for e in d.etapas] == ["Aterro parcial", "Obra pronta"]
    assert d.etapas[0].situacao == "Transitória" and d.etapas[1].situacao is None and d.etapas[1].sobrecarga is None
    assert c.calcular() and c.estado.estado == ATUALIZADO
    assert [e.etapa for e in c.resultado.estabilidade.etapas] == ["Aterro parcial", "Obra pronta"]
    assert _check(c.resultado, "Aterro parcial", "FS tombamento") == pytest.approx(71.025 / 5.832, rel=1e-3)
    c._linha_camada(espessura=1.2, gama=16.0, phi=30.0)
    c._linha_camada(espessura=1.5, gama=20.0, phi=35.0)
    d = c.dados()
    assert len(d.camadas) == 2 and d.camadas[1].phi == pytest.approx(math.radians(35.0))
    assert d.camadas[0].gama == pytest.approx(16.0, rel=1e-3)
    assert c.calcular()
    c.camadas.item(0, 0).setText("abc")
    assert not c.calcular() and c.estado.estado == FALHA and "camada, linha 1" in c.erro.text()
