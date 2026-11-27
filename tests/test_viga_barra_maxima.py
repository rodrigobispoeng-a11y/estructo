"""Pedido do Eng. Rodrigo (23/11/2026): nenhuma armadura com mais de 1200 cm; a barra mais longa é emendada por
traspasse (D-519). Oráculos feitos à mão:
- 20 m com ganchos de 20 cm, ℓ0 = 60 cm, emendas possíveis em 5, 10 e 15 m: a 1ª peça vai até no máximo
  (1200 − 20)/100 = 11,80 m, então a emenda cabe com o eixo até 11,80 − 0,30 = 11,50 → a de 10 m:
  peça 1 de 0 a 10,30 (C = 1030 + 20 = 1050); peça 2 de 9,70 a 20 (C = 1030 + 20 = 1050);
- 25 m reta, ℓ0 = 50 cm, sem ponto de emenda: eixo a 12,00 − 0,25 = 11,75 → peça 1 de 0 a 12,00 (C = 1200);
  peça 2 de 11,50 até 23,50 − 0,25 + 0,25 = 23,50 (C = 1200); peça 3 de 23,00 a 25 (C = 200)."""
from __future__ import annotations

import pytest

from estructo.vigas import armacao as am


def _barra(s1, ge=0.0, gd=0.0):
    return am.BarraViga(am.INFERIOR, 2, 16.0, 0.0, s1, ge, gd, "positivo")


def test_emenda_no_apoio_que_cabe():
    pecas = am.emendar(_barra(20.0, 20, 20), 0.60, [5.0, 10.0, 15.0])
    assert [(p.s0, p.s1, p.gancho_e, p.gancho_d) for p in pecas] == [
        pytest.approx((0.0, 10.30, 20, 0.0)), pytest.approx((9.70, 20.0, 0.0, 20))]
    assert [p.comprimento for p in pecas] == [1050, 1050]


def test_emenda_sem_ponto_fica_no_maximo():
    pecas = am.emendar(_barra(25.0), 0.50, [])
    assert [(p.s0, p.s1) for p in pecas] == [pytest.approx((0.0, 12.0)), pytest.approx((11.5, 23.5)),
                                             pytest.approx((23.0, 25.0))]
    assert [p.comprimento for p in pecas] == [1200, 1200, 200]
    assert all(p.comprimento <= am.COMPRIMENTO_MAXIMO_CM for p in pecas)


def test_barra_curta_nao_muda():
    assert am.emendar(_barra(8.0), 0.5, [4.0]) == [_barra(8.0)]
