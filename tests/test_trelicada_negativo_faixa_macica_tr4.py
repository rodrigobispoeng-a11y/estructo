"""TR.4 (10/12/2026, thread «Dimensionar treliçadas com negativo que não cabe»), D-1435.

A linha da grelha da faixa maciça junto da viga paralela às vigotas (da face à primeira fileira de blocos) era conferida
no negativo como a nervura de 9 cm comprimida embaixo; ela é concreto maciço na largura dela. O pico de canto dessa linha
recusava a laje (RAQUEL 02-SUPERIOR L111: 18,81 kN·m na linha de 34,25 cm, junto do canto; FERNANDO Superior L203:
11,18 kN·m na linha de 34,25 cm). Agora cada linha confere com a largura de concreto embaixo da faixa dela: a faixa menos
o que os blocos ocupam na transversal.
Oráculos: cálculo à mão no próprio teste (retângulo b × h comprimido embaixo, NBR 6118:2023 17.2, diagrama retangular
0,8x e 0,85·fcd, x/d ≤ 0,45 do 14.6.4.3) e a geometria dos blocos contada à mão.
"""
from __future__ import annotations

import math

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import trelicada as tl


class _Bloco:
    def __init__(self, x0, x1, y0, y1):
        self.contorno = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _sec():
    # a vigota das obras reais: nervura 9 cm, h = 16 (capa 4 + bloco 12), intereixo 49 (EPS H12/40/100)
    return tl.SecaoVigota(bw=0.09, bw_inferior=0.09, h=0.16, hf=0.04, bf=0.49, intereixo=0.49,
                          area_por_metro=0.0620)


def _as_retangulo(md_knm, b_cm, d_cm, fck=30.0):
    """cm²: As de flexão simples no retângulo b × d, à mão (17.2.2: 0,8x, 0,85·fcd; fyd = 50/1,15 kN/cm²)."""
    fcd, fyd, md = fck / 1.4 / 10, 50 / 1.15, md_knm * 100
    x = d_cm / 0.8 * (1 - math.sqrt(1 - 2 * md / (0.85 * fcd * b_cm * d_cm ** 2)))
    assert x / d_cm <= 0.45
    return md / ((d_cm - 0.4 * x) * fyd)


def _blocos():
    # vigotas em x; fileiras de blocos de 40 cm na transversal (y), intereixo 49: a primeira de 0,39 a 0,79, a segunda de
    # 0,88 a 1,28 (nervura de 9 cm entre elas); a faixa maciça da face da viga (y = 0,14) até a primeira fileira
    return [_Bloco(0.2, 1.2, 0.39, 0.79), _Bloco(1.2, 2.2, 0.39, 0.79), _Bloco(0.2, 2.2, 0.88, 1.28)]


def test_largura_comprimida_pelos_blocos():
    blocos = _blocos()
    # vigota corrente entre as fileiras (y = 0,835, faixa de 0,49: 0,59 a 1,08): blocos ocupam 0,59–0,79 e 0,88–1,08
    assert tl.largura_comprimida(blocos, "x", 0.835, 0.49) == pytest.approx(0.49 - 0.20 - 0.20)
    # linha da faixa maciça (y = 0,3125, b = 0,3425: 0,14125 a 0,48375): só 0,39–0,48375 é bloco (9,375 cm)
    assert tl.largura_comprimida(blocos, "x", 0.3125, 0.3425) == pytest.approx(0.3425 - 0.09375)
    # dois blocos da mesma fileira lado a lado na direção das vigotas contam uma vez (união na transversal)
    assert tl.largura_comprimida(blocos, "x", 0.59, 0.10) == pytest.approx(0.0)
    # vigotas em y: a transversal é x
    assert tl.largura_comprimida([_Bloco(0.0, 0.40, 0.0, 1.0)], "y", 0.45, 0.20) == pytest.approx(0.20 - 0.05)


def test_negativo_na_faixa_macica_confere_com_a_largura_dela():
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
    pan = type("P", (), {"nome": "L203"})()
    m, b = 32.65, 0.3425                     # FERNANDO L203 x0: 11,18 kN·m na linha da faixa maciça
    # como nervura de 9 cm não cabe (é a recusa de antes)
    with pytest.raises(tl.ErroTrelicada):
        tl.negativo(pan, "x0", "x", m, _sec(), par, faixas=[(m, b), (11.7, 0.49)])
    bw = b - 0.09375                          # 0,249 m de concreto embaixo (a conta do teste acima)
    c = tl.negativo(pan, "x0", "x", m, _sec(), par, faixas=[(m, b, bw), (11.7, 0.49, 0.09)])
    d = 16 - 2.5 - c.bitola / 20
    esperado = max(_as_retangulo(m * b, bw * 100, d) / b, _as_retangulo(11.7 * 0.49, 9, d) / 0.49)
    assert c.as_calc == pytest.approx(esperado, rel=1e-3)


def test_largura_nunca_menor_que_a_nervura_nem_maior_que_a_faixa():
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
    pan = type("P", (), {"nome": "L1"})()
    # bw lido menor que a nervura (bloco deslocado na faixa): vale a nervura; maior que a faixa: vale a faixa
    a = tl.negativo(pan, "x0", "x", 8.0, _sec(), par, faixas=[(8.0, 0.49, 0.05)])
    b = tl.negativo(pan, "x0", "x", 8.0, _sec(), par, faixas=[(8.0, 0.49)])
    assert a.as_calc == pytest.approx(b.as_calc)
    c = tl.negativo(pan, "x0", "x", 30.0, _sec(), par, faixas=[(30.0, 0.30, 0.9)])
    d = 16 - 2.5 - c.bitola / 20
    assert c.as_calc == pytest.approx(_as_retangulo(30.0 * 0.30, 30, d) / 0.30, rel=1e-3)


def test_vigota_corrente_continua_recusada_com_o_pico_grande():
    # a nervura corrente (9 cm) continua recusando o que não cabe: a correção não esconde o negativo grande da vigota
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
    pan = type("P", (), {"nome": "L107"})()
    with pytest.raises(tl.ErroTrelicada, match="bw = 9 cm"):
        tl.negativo(pan, "x1", "x", 26.1, _sec(), par, faixas=[(26.1, 0.49, tl.largura_comprimida(
            _blocos(), "x", 0.835, 0.49))])
