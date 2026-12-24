"""D-2629 (VI.11d2s10): negativo que pede mais aço que a última linha da tabela de barras do TQS (11 ø25 = 54,0 cm²): a
bitola fica a maior da tabela e só o número de barras cresce. Antes valia a escolha da D-2311 (a bitola de menor área), em
que 0,01 % no momento trocava a bitola, as camadas e o d′ (de 9,7 para 18,9 cm) e a As subia 6,8 %.

Caso: RELDTFNG do TQS V26, EST-OP-TRANS-16, Transição, V1 no P3 (b × h = 60 × 210 cm, c = 3, estribo ø10, C30 e CA-50 em
kgf/cm²), Mk = −73192,9 tf·cm: 26 ø25 pela As 131,83 (d = 205); 27 ø25 pela As 136,38; fica As = 136,56 com 27 ø25.
Conta à mão (NBR 6118:2023, 17.2.2: retângulo 0,8·x com 0,85·fcd; γc 1,4, γs 1,15, γf 1,4), kN e cm:
    n = ⌈0,968·As/4,9087⌉: 131,83 → 26; 136,38 → 27; 136,56 → 27.
    Camadas da D-2424: largura interna 60 − 2·(3 + 1) = 52; 10·2,5 + 9·2,5 + 2 = 49,5 < 52 → 10 por camada (o TQS põe 9);
    CG de 27 ø25 = 3 + 1 + 1,25 + (10·5 + 7·10)/27 = 9,694 cm (TQS 10,2); As = 136,2 cm², 0,3 % abaixo do TQS.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm

FCD = 29.42 / 1.4 / 10.0
FYD = 490.3 / 1.15 / 10.0
MK = 73192.9 * 9.80665 / 100.0              # tf·cm → kN·m
A25 = math.pi * 2.5 ** 2 / 4.0


def _as_a_mao(mk: float, d: float, b: float = 60.0) -> float:
    a, bb, c = 0.272 * b * FCD, -0.68 * b * FCD * d, mk * 1.4 * 100.0
    x = (-bb - math.sqrt(bb * bb - 4.0 * a * c)) / (2.0 * a)
    return 0.68 * b * FCD * x / FYD


def _par():
    par = dm.ParametrosViga(fck=29.42, fyk=490.3, cobrimento=0.03, phi_estribo=10.0, phi_long=16.0)
    return replace(par, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), max_barras_d=4, espacamentos_tqs_d=True,
                   tabela_barras_d=dm.TABELA_BARRAS_TQS, tolerancia_barras_d=0.032, cg_minimo_d=0.01,
                   escolha_direta_d=True)


def _flexao(mk: float):
    par = _par()
    return dm._flexao_pelo_arranjo(0.60, 2.10, 0.05, -1.4 * mk, par, None, None, par.crit, None)


@pytest.mark.parametrize("as_tqs, n", [(131.83, 26), (136.38, 27), (136.56, 27), (55.29, 11)])
def test_barras_como_o_reldtfng(as_tqs, n):
    assert dm.barras_do_arranjo(as_tqs, 0.60, _par()) == (n, 25.0)
    assert (n - 1) * A25 < 0.968 * as_tqs <= n * A25


def test_as_com_o_cg_de_27_barras_de_25():
    cg = 5.25 + (10 * 5.0 + 7 * 10.0) / 27
    r = _flexao(MK)
    assert r.d_linha == pytest.approx(cg, abs=1e-3)
    assert r.as_adotada == pytest.approx(_as_a_mao(MK, 210.0 - cg), rel=1e-3)
    assert r.as_adotada == pytest.approx(136.56, rel=0.005)          # RELDTFNG


def test_momento_quase_igual_nao_troca_a_bitola():
    areas = [_flexao(MK * (1.0 + k * 1e-4)).as_adotada for k in range(-10, 11)]
    assert max(areas) / min(areas) < 1.01                            # ±0,1 % no momento
