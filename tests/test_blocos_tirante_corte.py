"""Q.8b14: tirante no corte do sólido × Blévot.

Oráculos (cálculo à mão, Blévot e Frémy, 1967, fórmulas como em Alonso, Exercícios de Fundações, cap. de blocos):
1. Duas estacas a ±0,6 (e = 1,2), pilar 0,4 × 0,4 (ap = 0,4), h = 0,8, d' = max(0,05; 0) + 0,0125 = 0,0625 →
   d = 0,7375; P = 400 kN, γf = 1,4 → Nd = 560: T = 560·(2·1,2 − 0,4)/(8·0,7375) = 560·2/5,9 = 189,83 kN.
2. Quatro estacas em quadrado de lado e = 1,5, pilar 0,4: T de lado = Nd·(2e − ap)/(16d); o corte x = 0 atravessa dois
   lados: 2·T = Nd·2,6/(8d). Com h = 1,1, d = 1,1 − 0,0625 = 1,0375, P = 2000, γf = 1,4: 2800·2,6/8,3 = 877,11 kN.
3. O tirante do sólido é γf vezes a tração abaixo do centro da seção (`solido.secao`).
"""
import pytest

from estructo.fundacoes.blocos import solido as so
from estructo.fundacoes.blocos import tirante_corte as tc
from estructo.fundacoes.blocos.contrato import Carregamento, Esforcos
from tests.test_blocos_bielas import bloco_quatro
from tests.test_blocos_suspensao import bloco_duas


def test_blevot_duas_estacas_a_mao():
    b = bloco_duas()
    dados, motivo = tc.dados_automaticos(b, Carregamento("c", {"P1": Esforcos(N=400.0)}), 0.0625)
    assert motivo == "" and dados.n == 2
    assert dados.e == pytest.approx(1.2) and dados.ap == pytest.approx(0.4) and dados.d == pytest.approx(0.7375)
    assert tc.tirante_blevot(dados, 1.4) == pytest.approx(560 * 2.0 / (8 * 0.7375))


def test_blevot_quatro_estacas_dois_lados_no_corte():
    b = bloco_quatro()
    dados, _ = tc.dados_automaticos(b, Carregamento("c", {"P1": Esforcos(N=2000.0)}), 0.0625)
    assert dados.n == 4 and dados.e == pytest.approx(1.5)
    assert tc.tirante_blevot(dados, 1.4) == pytest.approx(2800 * 2.6 / (8 * 1.0375))


def test_fora_do_dominio_tem_motivo():
    from dataclasses import replace
    b = bloco_duas()
    b3 = replace(b, estacas=b.estacas + (type(b.estacas[0])("E3", 0.0, 0.3, 0.4),))
    dados, motivo = tc.dados_automaticos(b3, Carregamento("c", {}), 0.0625)
    assert dados is None and "2 ou 4 estacas" in motivo


def test_solido_e_gama_f_vezes_a_tracao_do_corte():
    """O sólido pede 3 ou mais estacas (D-210): o caso automático da tela é o de 4 estacas."""
    b = bloco_quatro()
    carga = Carregamento("c", {"P1": Esforcos(N=2000.0)}, com_peso_proprio=False)
    r = so.calcular(b, carga, passo=0.15)
    t = tc.calcular(b, carga, r, "x", 0.0, gama_f=1.4, d_linha=0.0625)
    assert t.solido == pytest.approx(1.4 * so.secao(r, "x", 0.0).tracao_inferior)
    assert t.blevot == pytest.approx(2800 * 2.6 / (8 * 1.0375))
    assert 0.3 < t.razao < 1.5                          # mesma ordem de grandeza


def test_aba_da_janela(qtbot):
    """A aba mostra o tirante do sólido e o Blévot em tf (unidade da tela) e aceita os dados à mão."""
    from estructo import unidades as un
    from estructo_ui.blocos.campo_tensoes import JanelaBlocoFlexivel
    b = bloco_quatro()
    carga = Carregamento("c", {"P1": Esforcos(N=2000.0)}, com_peso_proprio=False)
    j = JanelaBlocoFlexivel(b, carga, passo=0.15)
    qtbot.addWidget(j)
    j.calcular()
    t = j.tirante
    assert t is not None and t.eixo == "x" and t.posicao == pytest.approx(0.0) and t.blevot is not None
    uf = un.unidade_de_apresentacao("forca")
    textos = [j.tab_tirante.item(k, 1).text() for k in range(j.tab_tirante.rowCount())]
    assert any(uf in x for x in textos)
    assert j.tir_P.value() == pytest.approx(un.de_interna(2000.0, "forca", uf), abs=0.006)   # 2 casas na tela
    j.tir_mao.setChecked(True)                          # à mão: fórmula de 2 estacas com os mesmos P, e, ap, d
    j.tir_P.setValue(un.de_interna(400.0, "forca", uf))
    j.tir_e.setValue(1.2)
    j.tir_ap.setValue(0.4)
    j.tir_d.setValue(0.7375)
    j.tirante_no_corte()
    assert j.tirante.blevot == pytest.approx(560 * 2.0 / (8 * 0.7375), rel=1e-3)
