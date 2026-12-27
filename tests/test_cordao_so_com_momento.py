"""Auditoria de 26/12: o cordão isolado que só leva momento em volta do próprio eixo, sem força, saía com esforço zero."""
import numpy as np
import pytest

from estructo.aco.cordoes import Cordao, Grupo


def _grupo() -> Grupo:
    return Grupo([Cordao(np.zeros(3), np.array([0.2, 0.0, 0.0]), np.array([0.0, 0.0, 1.0]), 8.0, (8.0, 8.0))], da_chapa=True)


def test_momento_em_volta_do_cordao_sem_forca():
    """À mão: garganta de 4 mm e 0,20 m de cordão; q = 6·M/(L·a) = 6·0,03/(0,2·0,004) = 225 kN/m."""
    f = _grupo().forcas(np.zeros((1, 3)), np.array([[0.03, 0.0, 0.0]]), 0.004)
    assert np.linalg.norm(f, axis=2) == pytest.approx(np.full((1, 2), 225.0))


def test_e_o_limite_da_conta_com_forca():
    """Com 2 kN: 2/0,2 = 10 kN/m, mais os 225 do momento. Sem nada, zero."""
    m = np.array([[0.03, 0.0, 0.0], [0.0, 0.0, 0.0]])
    f = _grupo().forcas(np.array([[0.0, 0.0, 2.0], [0.0, 0.0, 0.0]]), m, 0.004)
    assert np.linalg.norm(f, axis=2) == pytest.approx(np.array([[235.0, 235.0], [0.0, 0.0]]))
