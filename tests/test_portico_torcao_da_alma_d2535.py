"""VI.11b2c (D-2535, 22/12/2026): a viga com laje entra no pórtico com a inércia à torção da ALMA b × h, como o TQS.

Medida no TQS V25 (FOR0001.POR/.RSX): J = |T|·L/(G·Δθ), com o giro das pontas de cada barra de viga; divisor 100.
EST-OP-PROTENDIDAS-5VI (Modelo VI): 1,2643e-5 m⁴ em todas as T de 20 × 60 e 4,388e-5 na de 25 × 100 (V6/V7).

Oráculo: a constante de Saint-Venant do retângulo pela série de Timoshenko e Goodier (Theory of Elasticity, 3ª ed.,
item 109), J = h·b³/3·[1 − 192·b/(π⁵·h)·Σ tanh(nπh/2b)/n⁵, n ímpar], calculada aqui sem o código do programa."""
import math

import pytest

from test_portico_area_da_alma_d2457 import _gerar
from test_portico_podio_norte_vi10d8m import _barras


def _saint_venant(b, h):
    serie = sum(math.tanh(n * math.pi * h / (2 * b)) / n ** 5 for n in range(1, 60, 2))
    return h * b ** 3 / 3.0 * (1.0 - 192.0 * b / (math.pi ** 5 * h) * serie)


def test_o_oraculo_e_a_medida_do_tqs():
    assert _saint_venant(0.20, 0.60) / 100 == pytest.approx(1.2643e-5, rel=2e-3)
    assert _saint_venant(0.25, 1.00) / 100 == pytest.approx(4.388e-5, rel=2e-3)


def test_viga_com_laje_com_a_torcao_da_alma():
    s, secoes = _gerar()
    barras = _barras(s, "V1") + _barras(s, "V2")
    assert barras and all(secoes[b.secao_id].forma == "T" for b in barras)
    for b in barras:
        assert secoes[b.secao_id].j == pytest.approx(_saint_venant(0.20, 0.50), rel=2e-3)


def test_criterio_desligado_soma_a_mesa_e_so_muda_a_torcao():
    s1, sec1 = _gerar()
    s0, sec0 = _gerar(portico_viga_torcao_da_alma=0.0)
    for b1, b0 in zip(_barras(s1, "V1"), _barras(s0, "V1")):
        a, b = sec1[b1.secao_id], sec0[b0.secao_id]
        assert b.j > a.j * 1.05
        assert (a.area, a.iy, a.iz, a.iyz) == (b.area, b.iy, b.iz, b.iyz)
