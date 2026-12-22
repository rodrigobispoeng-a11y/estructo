"""VI.11z6: o «Asw calc. (cis. + torção)» do Estructo no placar é comparável ao «Asw[C+T]» do RELGER do TQS, que já é o
maior entre a soma calculada e a taxa mínima (obra-padrão, Piso 2, V6 vão 1: Asw[C] 0,0 + 2 × Asw-1R 0,5 = 1,0 <
Aswmin 1,7 → Asw[C+T] 1,7 cm²/m). Com a mínima única (CAL.5, D-1822) e torção, o `por_ramo` dos estribos do Estructo
é a soma CALCULADA (a mínima entra pelo espaçamento, `total_min`).

Conta à mão: bw = 15 cm, C30, fctm = 0,3·30^(2/3) = 2,896 MPa; ρw,mín = 0,2·2,896/500 = 0,1159 %;
Asw,mín = 0,001159·15 = 0,01738 cm²/cm = 1,738 cm²/m. Cortante calculada 0, torção 0,0033 cm²/cm por ramo nos 2
ramos: soma 0,0066 cm²/cm = 0,66 cm²/m < 1,738 → 1,738 cm²/m."""
from types import SimpleNamespace

import pytest

from estructo.tqs.comparar_vigas import _asw_cisalhamento_torcao


def _cort(asw_calc, por_ramo, ramos, total_min):
    return SimpleNamespace(cortante=SimpleNamespace(asw_calc=asw_calc),
                           estribos=SimpleNamespace(por_ramo=por_ramo, ramos=ramos, total_min=total_min))


def test_soma_calculada_abaixo_da_minima_vale_a_minima():
    asw_min = 0.2 * (0.3 * 30 ** (2 / 3)) / 500 * 15
    assert asw_min * 100 == pytest.approx(1.738, abs=1e-3)
    assert _asw_cisalhamento_torcao(_cort(0.0, 0.0033, 2, asw_min)) * 100 == pytest.approx(1.738, abs=1e-3)


def test_soma_calculada_acima_da_minima_vale_a_soma():
    assert _asw_cisalhamento_torcao(_cort(0.010, 0.0135, 2, 0.01738)) == pytest.approx(0.027)
