"""D-2065 (Eng. Rodrigo, cartão de 13/12/2026, «Critério, padrão 8 %»): taxa máxima dos pilares como critério
`pilares_taxa_maxima` (17.3.5.3.2; padrão 8 %, o TQS do escritório usa 9 %).

Caso à mão: 20 × 50 cm, Ac = 1000 cm², 10 φ 25 (As = 10·4,909 = 49,09 cm²). Na emenda, 2·As = 98,17 cm²:
- 8 %·Ac = 80 cm² < 98,17 → reprova;
- 9 %·Ac = 90 cm² < 98,17 → reprova;
- 10 %·Ac = 100 cm² ≥ 98,17 → passa.
Sem contar a emenda, 49,09 cm² passa nos três.
"""
from __future__ import annotations

import math

import pytest

from estructo.concreto.secao import Barra
from estructo.pilares.verificacao import verificar_arranjo
from tests.test_pilar_verificacao import por_item, secao

DEZ_25 = [Barra(x, y, 25.0) for x in (-0.06, 0.06) for y in (-0.20, -0.10, 0.0, 0.10, 0.20)]


@pytest.mark.parametrize("taxa, ok", [(0.08, False), (0.09, False), (0.10, True)])
def test_taxa_maxima_na_emenda(taxa, ok):
    v = por_item(verificar_arranjo(secao(DEZ_25), [("C1", 1000.0, 0.0, 0.0)], emenda_traspasse=True,
                                   taxa_maxima=taxa))["17.3.5.3.2"]
    assert v.valor == pytest.approx(2 * 10 * math.pi * 0.025 ** 2 / 4)
    assert v.limite == pytest.approx(taxa * 0.10)
    assert v.ok is ok
    assert f"{100 * taxa:g}%·Ac" in v.porque


def test_padrao_continua_8_por_cento():
    v = por_item(verificar_arranjo(secao(DEZ_25), [("C1", 1000.0, 0.0, 0.0)]))["17.3.5.3.2"]
    assert v.limite == pytest.approx(80.0e-4) and "8%·Ac" in v.porque


def test_criterio_padrao_8_por_cento_e_vai_ao_arranjo():
    from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
    o = opcoes_dos_criterios()
    assert o.taxa_maxima == pytest.approx(0.08) and OpcoesPilar().taxa_maxima == pytest.approx(0.08)
    assert OpcoesPilar(taxa_maxima=0.09).kw_arranjo()["taxa_maxima"] == pytest.approx(0.09)
    from estructo.modelo import Criterio
    o9 = opcoes_dos_criterios([Criterio("pilares_taxa_maxima", 9.0)])
    assert o9.taxa_maxima == pytest.approx(0.09) and o9.kw_arranjo()["taxa_maxima"] == pytest.approx(0.09)


def test_calculadora_usa_a_taxa_do_criterio():
    """20 × 50 cm, C30, Nd = 3000 kN: nenhum arranjo cabe; a recusa do mais pesado cita o teto do critério
    (8 %·1000 = 80 cm²; 9 %·1000 = 90 cm²), o que mostra a taxa chegando à busca pela calculadora."""
    from estructo.pilares.arranjos import SemArranjo
    from estructo.pilares.calculadora import DadosPilar, calcular
    from estructo.pilares.opcoes import OpcoesPilar
    for taxa, teto in ((0.08, "8%·Ac = 80.00"), (0.09, "9%·Ac = 90.00")):
        d = DadosPilar(b=0.20, h=0.50, comprimento=2.8, le_x=2.8, le_y=2.8, fck=30.0, cobrimento=0.03,
                       estribo_mm=5.0, n=3000.0, opcoes=OpcoesPilar(taxa_maxima=taxa))
        with pytest.raises(SemArranjo, match=teto):
            calcular(d)
