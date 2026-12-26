"""Propriedades da barra escolhida no 3D (pedido do Eng. Rodrigo de 27/11/2026: «selecionar uma barra no 3D e as
propriedades dela serem mostradas no painel»).

Oráculo à mão, barra em L de Ø10 CA-50, eixo (0; 0; 0) → (1; 0; 0) → (1; 0; 0,5) m, pino da norma:
- pino 5ø = 50 mm (NBR 6118:2023, 9.4.2.3, CA-50 ø < 20); raio no eixo r = 50/2 + 10/2 = 30 mm;
- recuo do canto de 90°: r·tan 45° = 0,030 m; retos 1 − 0,03 = 0,970 e 0,5 − 0,03 = 0,470 m; arco 0,03·π/2 =
  0,047124 m → comprimento 1,487124 m;
- massa linear (NBR 7480): 7850·π·0,010²/4 = 0,616538 kg/m → 0,616538·1,487124 = 0,916868 kg;
- envolvente 1,15·10 = 11,5 mm (D-150).
"""
from __future__ import annotations

import pytest

from estructo.colisao import propriedades as pp
from estructo.colisao.barra3d import Barra3D


def _l(**extra):
    return Barra3D("N3#1", ((0, 0, 0), (1, 0, 0), (1, 0, 0.5)), 10.0, marca=3, elemento="V1", **extra)


def test_barra_em_l_a_mao():
    d = dict(pp.propriedades(_l()))
    assert d["Posição"] == "N3" and d["Elemento"] == "V1"
    assert d["Bitola"] == "ø10 mm" and d["Aço"] == "CA-50"
    assert d["Uso"] == "Longitudinal" and d["Forma"] == "aberta, 1 dobra"
    assert d["Comprimento"] == "1,487 m"
    assert d["Pino de dobra"] == "50 mm (norma)"
    assert d["Diâmetro envolvente"] == "11,5 mm"
    assert d["Peso"] == "0,92 kg"
    assert pp.comprimento(_l()) == pytest.approx(1.487124, abs=1e-6)
    assert pp.peso(_l()) == pytest.approx(0.916868, abs=1e-6)


def test_estribo_fechado_e_pino_informado():
    est = Barra3D("E", ((0, 0, 0), (0.2, 0, 0), (0.2, 0, 0.4), (0, 0, 0.4)), 6.3, uso="estribo", papel="estribo",
                  fechada=True, pino=40.0, marca=7)
    d = dict(pp.propriedades(est))
    assert d["Bitola"] == "ø6,3 mm" and d["Uso"] == "Estribo"
    assert d["Forma"] == "fechada, 4 dobras" and d["Pino de dobra"] == "40 mm"
    assert d["Elemento"] == "—"


def test_varias_barras_somam():
    b = _l()
    n, comp, kg = pp.resumo([b, b, b])
    assert n == 3 and comp == pytest.approx(3 * 1.487124, abs=1e-6) and kg == pytest.approx(3 * 0.916868, abs=1e-6)
    assert pp.iguais(b, [b, Barra3D("x", ((0, 0, 0), (1, 0, 0)), 10.0, marca=3, elemento="V2"), b]) == 2
