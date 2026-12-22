"""D-1815 (11/12/2026, OBRA-9): o bloco de enchimento da treliçada que entra alguns centímetros na planta da viga é
descontado do peso próprio na parte que fica fora da viga (antes ficava inteiro sem desconto).

Oráculo: o superelemento da laje da Cobertura da OBRA-9 no TQS V22 (Cobertura/FOR0005MSE.GRE, caso 7 «Peso Próprio -
VTN», pasta privada). As fileiras de blocos H16/40/100 da L302 e da L303 encostam na V301 e na V304 entrando 1,7 cm na
planta delas; o TQS desconta esses blocos: L302 176 kN em 97,1 m² (1,82 kN/m²), L303 106 kN em 61,1 m². O Estructo
deixava 59 + 38 blocos sem desconto (2,68 kN/m², +142 kN na Cobertura, e a carga a mais nos pilares deslocava a
Cobertura sob as cargas verticais).

Caso de teste: o da S.5 (`test_fatia_laje_trelicada.test_peso_proprio_da_trelicada_pelos_blocos`): L1 de 4,0 × 3,0
entre eixos, vigas de 20 (vão útil 3,8 × 2,8), maciça recortada 1,7024 m³, blocos H12/30/100 (h 0,12, largura 0,30)
em 7 fileiras (6 de 0,30 e a última de 0,28), 3,8 m cada. Aqui todos os blocos descem 2 cm: a 1ª fileira fica de
y 0,08 a 0,38 e entra 2 cm na V1 (face em y 0,10); a última vai de 2,60 a 2,88, livre. Cálculo à mão:
    blocos fora das vigas: 0,12 · 3,8 · (6 · 0,30 + 0,28 − 0,02) = 0,12 · 3,8 · 2,06 = 0,93936 m³
    PP = 25 · (1,7024 − 0,93936) = 25 · 0,76304 = 19,076 kN
    (regra antiga, a 1ª fileira sem desconto: 25 · (1,7024 − 0,12 · 3,8 · 1,78) = 22,268 kN)
"""
import pytest

from test_fatia_laje_trelicada import _com_blocos, _duas


def test_bloco_que_entra_na_viga_desconta_a_parte_fora():
    from estructo.cargas import somatorios as so
    proj, ed, tipo = _duas()
    l1 = tipo.lajes[0]
    _com_blocos(proj, ed, tipo)
    for v in l1.nervura.vazios:
        v.centro = (v.centro[0], v.centro[1] - 0.02)
    s = so.somar(proj, ed, tipo.id)
    pp = [p for p in s.parcelas if p.caso == "PP" and p.elemento_id == l1.id]
    assert len(pp) == 1 and "28 blocos" in pp[0].descricao
    assert pp[0].medida == pytest.approx(1.7024 - 0.12 * 3.8 * 2.06)
    assert pp[0].total == pytest.approx(19.076)
    assert any("L1: 4 bloco(s) entram na planta de viga ou pilar" in a for a in s.avisos)
