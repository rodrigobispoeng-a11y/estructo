"""Caso GEO5-A (`docs/validacao-geo5/Caso-GEO5-A.md`): kh por camada de um memorial externo (GEO5 demo 5.2019), contra a fórmula de Schmitt do item 8.41c (D-157).

ORÁCULO externo: kh em MN/m³, com ν = 0,3 e EI = E·I = 25 000 MPa × 2,51·10⁻³ m⁴/m = 62 750 kN·m²/m. Diferença aceita: arredondamento do memorial (duas casas), até 0,05 %.
"""
import pytest

from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS


@pytest.mark.parametrize('E,kh', [(9., 14.70), (13.5, 25.24), (21., 45.49), (51., 148.50), (87., 302.68)])
def test_kh_schmitt_contra_memorial_externo(E, kh):
    assert DS.kh_schmitt(E, 62750.) / 1000. == pytest.approx(kh, rel=5e-4)
