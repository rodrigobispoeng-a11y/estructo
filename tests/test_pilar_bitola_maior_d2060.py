"""D-2060 (11/12/2026, OBRA-7 × TQS): entre os arranjos que passam, a maior bitola com área até a folga do critério
acima da do arranjo de menor peso (como o TQS Pilar no LISPIL da OBRA-7).

Caso à mão: pilar 20 × 40 cm (b em x), C30, c = 3 cm, estribo φ5, Nd = 300 kN centrado, ℓe = 2,0 m. As,mín
(NBR 6118:2023, 17.3.5.3.1) = máx(0,15·Nd/fyd; 0,4 %·Ac) = máx(0,15·300/43,48 = 1,03; 0,004·800 = 3,20) = 3,20 cm².
Barras por área (18.4.2.2: uma em cada canto; espaçamento entre eixos na face de 40 cm = 40 − 2·(3 + 0,5 + φ/2) ≈
31,7 cm ≤ 40 cm e ≤ 2b, então 4 barras bastam):
- 4 φ10 = 3,14 cm² < 3,20: não passa;
- 6 φ10 = 4,71 cm²: o menor peso;
- 4 φ12,5 = 4,91 cm² = 4,71 × 1,042: dentro de 10 %, fora de 3 %;
- 4 φ16 = 8,04 cm² = 4,71 × 1,71: fora.
O momento mínimo M1d,mín = 300·(0,015 + 0,03·0,20) = 6,3 kN·m na direção fraca é folgado para esses arranjos.
"""
from __future__ import annotations

import math

import pytest

from estructo.pilares.calculadora import DadosPilar, calcular
from estructo.pilares.opcoes import OpcoesPilar


def _caso(folga):
    d = DadosPilar(b=0.20, h=0.40, comprimento=2.0, le_x=2.0, le_y=2.0, fck=30.0, cobrimento=0.03, estribo_mm=5.0,
                   n=300.0, opcoes=OpcoesPilar(folga_bitola_maior=folga))
    return calcular(d).escolha


def _area(n, phi):
    return n * math.pi * (phi / 10) ** 2 / 4


def test_sem_folga_fica_o_menor_peso():
    e = _caso(0.0)
    assert (e.arranjo.n_barras, e.arranjo.bitola_mm) == (6, 10.0)
    assert e.arranjo.area * 1e4 == pytest.approx(_area(6, 10.0))


def test_folga_de_10_por_cento_leva_a_bitola_maior():
    e = _caso(0.10)
    assert (e.arranjo.n_barras, e.arranjo.bitola_mm) == (4, 12.5)
    assert e.arranjo.area * 1e4 == pytest.approx(_area(4, 12.5))
    assert _area(4, 12.5) / _area(6, 10.0) == pytest.approx(1.0417, abs=1e-4)
    nota = [m for a, m in e.recusados if (a.n_barras, a.bitola_mm) == (6, 10.0)]
    assert nota and "D-2060" in nota[0]


def test_folga_menor_que_a_diferenca_fica_o_menor_peso():
    e = _caso(0.03)
    assert (e.arranjo.n_barras, e.arranjo.bitola_mm) == (6, 10.0)


def test_criterio_padrao_e_10_por_cento():
    from estructo.pilares.opcoes import opcoes_dos_criterios
    assert opcoes_dos_criterios().folga_bitola_maior == pytest.approx(0.10)


def test_estribo_pela_tabela_do_escritorio_d2062():
    """D-2062 (cartão de 11/12/2026): φt mínimo pela maior φℓ, tabela do TQS do escritório: φ10 → φ5; 12,5 a 20 →
    φ6,3; 25 → φ8. No caso acima (4 φ12,5 com a folga), a 18.4.3 aceitaria φ5 (12,5/4 = 3,1 mm) e a tabela pede φ6,3;
    s ≤ mín(20 cm; b = 20 cm; 12·12,5 = 15 cm) = 15 cm (18.4.3)."""
    from estructo.pilares.transversal import estribo_minimo_da_tabela
    assert [estribo_minimo_da_tabela(p) for p in (10.0, 12.5, 16.0, 20.0, 25.0)] == [5.0, 6.3, 6.3, 6.3, 8.0]
    d = DadosPilar(b=0.20, h=0.40, comprimento=2.0, le_x=2.0, le_y=2.0, fck=30.0, cobrimento=0.03, estribo_mm=None,
                   n=300.0, opcoes=OpcoesPilar(folga_bitola_maior=0.10, estribo_tabela=True))
    r = calcular(d)
    assert (r.escolha.arranjo.n_barras, r.escolha.arranjo.bitola_mm) == (4, 12.5)
    assert (r.transversal.phi_t, r.transversal.s) == (6.3, 150.0)
    sem = calcular(DadosPilar(**{**d.__dict__, "opcoes": OpcoesPilar(folga_bitola_maior=0.10)}))
    assert sem.transversal.phi_t == 5.0


def test_criterio_padrao_do_estribo_e_a_tabela():
    from estructo.pilares.opcoes import opcoes_dos_criterios
    assert opcoes_dos_criterios().estribo_tabela
