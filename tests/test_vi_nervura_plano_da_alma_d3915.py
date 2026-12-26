"""D-3915 (VI.11j5, 26/12/2026): no superelemento do Modelo VI a nervura tem, no plano do piso, só a inércia da alma.

Oráculo do TQS V25: FOR*MSE.GRE das OBRAS 6, 9 e 15 (só no material privado): nas 38 seções T de nervura, I3 = h·bw³/12.
À mão, na de 9 × 20 com capa de 4 e intereixo de 49 (cm): alma 0,20·0,09³/12 = 1,215·10⁻⁵ m⁴; o T inteiro,
0,04·0,49³/12 + 0,16·0,09³/12 = 4,019·10⁻⁴ m⁴, 33 vezes mais."""
from types import SimpleNamespace as NS

import pytest

from estructo import criterios as cr
from estructo.analitico import modelo_vi as mv

T_INTEIRO = 0.04 * 0.49 ** 3 / 12 + 0.16 * 0.09 ** 3 / 12


def _secao(forma="T_nervura", iz=T_INTEIRO, bw=(0.09, 0.09)):
    return NS(forma=forma, iz=iz, dimensoes=(("h", 0.20), ("bw_inferior", bw[0]), ("bw_superior", bw[1])))


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["portico_vi_nervura_plano_da_alma"].padrao == 1.0


def test_fator_leva_a_inercia_da_alma():
    assert T_INTEIRO == pytest.approx(4.019e-4, rel=1e-3)
    assert mv._inercia_da_alma_no_plano(_secao()) * T_INTEIRO == pytest.approx(1.215e-5, rel=1e-6)


def test_alma_inclinada_pela_largura_media():
    # bw de 7 a 11 cm: média 9, a mesma inércia
    assert mv._inercia_da_alma_no_plano(_secao(bw=(0.07, 0.11))) * T_INTEIRO == pytest.approx(1.215e-5, rel=1e-6)


def test_faixa_macica_e_secao_menor_que_a_alma_nao_mudam():
    assert mv._inercia_da_alma_no_plano(_secao(forma="Retangular")) == 1.0
    assert mv._inercia_da_alma_no_plano(_secao(iz=1.0e-6)) == 1.0
