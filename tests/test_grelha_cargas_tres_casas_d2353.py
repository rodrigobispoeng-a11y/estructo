"""VI.11z21 (D-2353): cargas distribuídas da grelha com 3 casas em tf/m por barra e por caso, como o TQS V26 grava no
FOR*M.GRE (critério `grelha_cargas_tres_casas_tqs`, desligado).

Oráculo (cálculo manual e o .GRE do TQS da obra-padrão, Tipo, FOR0005M.GRE, casos 2 a 4): a carga exata da barra de
laje vai ao número de 3 casas em tf/m, meia unidade para longe do zero:
  0,0506 → 0,051; 0,01687 → 0,017; 0,01629 → 0,016; −0,04894 → −0,049 (valores do Estructo × o .GRE, barra a barra);
  0,0005 → 0,001; 0,00049 → 0,000.
Barra com duas parcelas no mesmo caso (laje 0,010 tf/m + parede 0,00633 tf/m = 0,01633 tf/m, o .GRE grava 0,016 —
P16 do Piso 2, VI.11z7): a soma vai a 0,016 e cada parcela leva a mesma proporção, 0,016/0,01633.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import cargas as ac
from estructo.analitico import contrato as ct
from estructo.unidades import KN_POR_TF

TF = 9.80665            # kN por tf (o fator do projeto)


def test_fator_tf_kn():
    assert KN_POR_TF == pytest.approx(TF, abs=1e-12)


@pytest.mark.parametrize("exato, gravado", [(0.0506, 0.051), (0.01687, 0.017), (0.01629, 0.016), (-0.04894, -0.049),
                                            (0.0005, 0.001), (0.00049, 0.0), (-0.688, -0.688)])
def test_tres_casas(exato, gravado):
    assert ac._tres_casas(exato) == pytest.approx(gravado, abs=1e-12)


def _carga(caso, barra, q_tf, elemento="L1", trecho=None):
    origem = (ct.OrigemAnalitica(elemento, 1, "carga", None, 1, 1, "cargas_lancadas"),)
    return ct.CargaBarra(f"C-{caso}-{barra}-{elemento}", caso, barra, (0.0, 0.0, -q_tf * TF), origem, trecho)


def test_soma_da_barra_por_caso():
    cargas = [_carga("PP", "B1", 0.010), _carga("PP", "B1", 0.00633, "PAR1"), _carga("Variável", "B1", 0.01687),
              _carga("PP", "B2", 0.0506)]
    saida = ac.cargas_em_tres_casas_tf(cargas)
    q = {(c.barra_id, c.caso, c.origem[0].elemento_id): -c.q[2] / TF for c in saida}
    k = 0.016 / 0.01633
    assert q[("B1", "PP", "L1")] == pytest.approx(0.010 * k, abs=1e-12)
    assert q[("B1", "PP", "PAR1")] == pytest.approx(0.00633 * k, abs=1e-12)
    assert q[("B1", "PP", "L1")] + q[("B1", "PP", "PAR1")] == pytest.approx(0.016, abs=1e-12)
    assert q[("B1", "Variável", "L1")] == pytest.approx(0.017, abs=1e-12)        # o outro caso, à parte
    assert q[("B2", "PP", "L1")] == pytest.approx(0.051, abs=1e-12)


def test_carga_parcial_e_zero_ficam():
    cargas = [_carga("PP", "B1", 0.01633, trecho=(0.0, 0.5)), _carga("PP", "B3", 0.0)]
    saida = ac.cargas_em_tres_casas_tf(cargas)
    assert saida[0] is cargas[0]
    assert saida[1].q[2] == 0.0 and not math.isnan(saida[1].q[2])


def test_criterio_desligado_por_padrao():
    from estructo import criterios as cr
    assert cr.valor_efetivo("grelha_cargas_tres_casas_tqs", [], "NBR 6118:2023", edificio="E1").valor is False
