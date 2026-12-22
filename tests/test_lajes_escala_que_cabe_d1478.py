"""D-1478 (10/12/2026, OBRA-2 × entrega 025–027, A1 em 1:75): a planta de lajes que não cabe na A1 na escala dos
critérios vai à escala seguinte.

Oráculo: A1, moldura x 25–831 e y 10–584, coluna de notas a partir de x = 651, afastamento 10 → área útil
651 − 25 − 2·10 = 606 mm × 584 − 10 − 2·10 = 554 mm. Planta de 42,4 m × 22,7 m (OBRA-2): em 1:50, 848 mm > 606 → não
cabe; em 1:75, 565,3 × 302,7 mm → cabe. Planta de 25 m × 20 m em 1:50: 500 × 400 → cabe.
"""
from types import SimpleNamespace

import pytest

from estructo.aplicacoes import laje_desenho as ld


@pytest.mark.parametrize("largura, altura, escala, cabe", [(42.4, 22.7, 50, False), (42.4, 22.7, 75, True),
                                                           (25.0, 20.0, 50, True)])
def test_cabe_na_folha_d1478(monkeypatch, largura, altura, escala, cabe):
    from estructo.desenho import documento as dd
    monkeypatch.setattr(dd, "caixa", lambda doc: (0.0, 0.0, largura, altura))
    assert ld._cabe_na_folha(SimpleNamespace(escala=escala)) is cabe
