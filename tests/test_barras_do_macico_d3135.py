"""D-3135 (VI.11f4h): quantas barras de vigota o TQS põe num vão maciço da treliçada.

Oráculo: as larguras medidas nas grelhas do TQS (D-2545, D-2632 e a faixa de 147 cm da OBRA-12, com 12 linhas: 3 de 13 cm e 9
de 12 cm somam 147)."""
from __future__ import annotations

import pytest

from estructo.lajes.trelicada import barras_do_macico

MEDIDO = {12: 1, 20.5: 1, 21.2: 1, 22: 2, 24: 2, 33: 2, 34.5: 2, 35: 3, 36: 3, 46: 3, 48: 4, 55: 4, 147: 12}


@pytest.mark.parametrize("cm, n", MEDIDO.items())
def test_larguras_medidas_no_tqs(cm, n):
    assert barras_do_macico(cm / 100.0, 0.13) == n


def test_acompanha_a_largura_da_vigota():
    # vigota de 26 cm, o dobro: as mesmas contagens com o dobro do vão
    assert [barras_do_macico(2 * cm / 100.0, 0.26) for cm in MEDIDO] == list(MEDIDO.values())
