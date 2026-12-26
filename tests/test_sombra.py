"""Sombra planar do estilo «Detalhe BIM» (30/11/2026). Oráculo à mão: a sombra de um ponto à altura h sobre o chão,
com o sol à elevação e, fica a h / tan(e) do pé do ponto, do lado oposto ao sol."""
from __future__ import annotations

import math

import pytest

from estructo.geometria.sombra import direcao_sol, projetar


def test_sol_unitario_e_na_direcao_pedida():
    s = direcao_sol(0.0, 45.0)
    assert list(s) == pytest.approx([math.sqrt(0.5), 0.0, math.sqrt(0.5)])
    assert list(direcao_sol(90.0, 90.0)) == pytest.approx([0.0, 0.0, 1.0], abs=1e-12)


def test_ponto_a_2m_com_sol_a_45_e_a_30_graus():
    # sol a leste (azimute 0) a 45°: 2 / tan 45° = 2 m para oeste
    p = projetar([(0.0, 0.0, 2.0)], direcao_sol(0.0, 45.0), 0.0)
    assert list(p[0]) == pytest.approx([-2.0, 0.0, 0.0], abs=1e-12)
    # sol ao norte (azimute 90°) a 30°: 2 / tan 30° = 3,4641 m para o sul; chão em z = 0,5 → altura 1,5 m: 2,5981 m
    p = projetar([(1.0, 1.0, 2.0)], direcao_sol(90.0, 30.0), 0.5)
    assert list(p[0]) == pytest.approx([1.0, 1.0 - 1.5 / math.tan(math.radians(30.0)), 0.5], abs=1e-12)


def test_ponto_no_chao_fica_no_lugar_e_sol_no_horizonte_recusa():
    p = projetar([(3.0, -2.0, 0.0)], direcao_sol(), 0.0)
    assert list(p[0]) == pytest.approx([3.0, -2.0, 0.0], abs=1e-12)
    with pytest.raises(ValueError):
        projetar([(0.0, 0.0, 1.0)], (1.0, 0.0, 0.0), 0.0)
