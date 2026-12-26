"""Conexão automática da ponta da viga na viga perpendicular (09/11/2026 22h19). Oráculos por geometria à mão."""
from __future__ import annotations

import math

import pytest

from estructo.geometria.ligacao_vigas import FOLGA_M, ligar_ponta

V_VERTICAL = ([(5.0, 0.0), (5.0, 10.0)], 0.20)           # eixo x = 5, b = 20 cm


def test_ponta_antes_do_eixo_estica_ate_ele():
    # clique em (4,8; 3): 0,20 m do eixo (≤ 0,10 + 0,20); a reta y = 3 corta x = 5 em (5; 3)
    pts, k = ligar_ponta([(0.0, 3.0), (4.8, 3.0)], [V_VERTICAL])
    assert pts == [(0.0, 3.0), (5.0, 3.0)] and k == 0


def test_ponta_alem_do_eixo_volta_e_mantem_a_direcao():
    # trecho inclinado de (0; 0) a (5,2; 2,6): reta y = 0,5x; corta x = 5 em (5; 2,5)
    pts, k = ligar_ponta([(0.0, 0.0), (5.2, 2.6)], [V_VERTICAL])
    assert pts[-1] == (pytest.approx(5.0), pytest.approx(2.5)) and k == 0


def test_longe_ou_paralela_nao_liga():
    assert ligar_ponta([(0.0, 3.0), (4.6, 3.0)], [V_VERTICAL]) == ([(0.0, 3.0), (4.6, 3.0)], None)   # 0,40 > 0,30
    assert ligar_ponta([(4.9, 0.0), (4.9, 3.0)], [V_VERTICAL])[1] is None                          # paralela
    # 10°: quase paralela (abaixo dos 15° mínimos), não liga
    assert ligar_ponta([(4.0, 0.0), (4.9, 0.9 / math.tan(math.radians(10.0)))], [V_VERTICAL])[1] is None


def test_viga_inclinada_tambem_liga_no_eixo():
    # pedido de 10/11/2026: a 45°, reta y = x − 2 corta x = 5 em (5; 3); clique a 0,10 m do eixo
    pts, k = ligar_ponta([(2.0, 0.0), (4.9, 2.9)], [V_VERTICAL])
    assert k == 0 and pts[-1] == (pytest.approx(5.0), pytest.approx(3.0))


def test_fora_do_trecho_nao_liga_no_prolongamento():
    assert ligar_ponta([(0.0, 12.0), (4.9, 12.0)], [V_VERTICAL])[1] is None        # y = 12 > 10 + 0,30
    assert ligar_ponta([(0.0, 10.2), (4.9, 10.2)], [V_VERTICAL])[1] is None        # além da ponta (y = 10)
    pts, k = ligar_ponta([(0.0, 10.0), (4.9, 10.0)], [V_VERTICAL])                  # na ponta ainda liga
    assert k == 0 and pts[-1] == (pytest.approx(5.0), pytest.approx(10.0))


def test_escolhe_a_mais_proxima():
    outra = ([(5.3, 0.0), (5.3, 10.0)], 0.20)
    pts, k = ligar_ponta([(0.0, 3.0), (5.25, 3.0)], [V_VERTICAL, outra])
    assert k == 1 and pts[-1] == (pytest.approx(5.3), 3.0)
    assert FOLGA_M == 0.20
