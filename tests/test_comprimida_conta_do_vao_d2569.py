"""D-2569 (VI.11d2s6, 23/12/2026): a armadura de baixo do vão (RELDTFPS do TQS) usa a As′ de uma conta própria do
negativo das pontas, sem a bitola única do apoio, que para quando o CG das barras não aumenta.

Caso do EST-OP-TRANS-5, Piso 2, V6 à direita do vão 1 (apoio P7; 15 × 50 cm, c = 3, estribo ø5), Mk = −1421 tf·cm, C30 e
CA-50 lidos em kgf/cm² (D-2429). Conta à mão (NBR 6118:2023, 17.2.2 e 17.2.4.1), kN e cm. Refeita na D-2607 com os dados de
entrada lidos no RELDTFPS (d′ inicial 4,75, x = 0,448·d, comprimida em d″ = 3 + 0,6 + 0,5 = 4,1, tolerância de 3 %; antes 4,6,
0,45, 4,3 e 3,2 %); os valores do TQS são os mesmos e a folga contra eles caiu de 2 % para 0,02 cm²:
    fcd = 29,42/14 = 2,10143; fyd = 490,33/11,5 = 42,637; Md = 1,4·1421·9,80665 = 19 509.
    1.ª passada, d = 45,25: x = 20,272; Rc = 0,68·15·fcd·x = 434,5; Mlim = 434,5·(45,25 − 8,109) = 16 138; ΔM = 3 371;
      As′ = 3 371/(41,15·fyd) = 1,92; As = 434,5/fyd + 1,92 = 12,11 → 0,97·12,11 = 11,75
      → 1.ª linha da tabela que cobre: 4 ø20 (12,57; 5 ø16 dá 10,05), uma por camada: CG = 3 + 0,6 + 1 + 1,5·4 = 10,6.
    2.ª passada, d = 39,4: x = 17,651; Rc = 378,3; Mlim = 378,3·32,34 = 12 235; ΔM = 7 274; As′ = 7 274/(35,3·fyd)
      = 4,833; As = 8,873 + 4,833 = 13,71 → 0,97·13,71 = 13,30 → 3 ø25 (14,73), CG = 4,85 + 5 = 9,85 < 10,6: para.
TQS (só leitura, fora do repositório): RELDTFPS As 12,11/Asl 1,92 (4 ø20, ycg 10,6) e As 13,71/Asl 4,83 (3 ø25, ycg
9,9), e o RELGER lista As do vão 4,83. O RELDTFNG do mesmo ponto acaba em 3 ø25 com As 13,44/Asl 4,37.
"""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.vigas import dimensionamento as dm
from tests.test_vigas_tolerancia_barras_d2491 import _par as _par_tqs

FCD, FYD = 29.42 / 14.0, 490.33 / 11.5
TF_CM = 9.80665                          # kN·cm


def _a_mao(mk_tfcm: float, d_l: float) -> tuple[float, float]:
    """(As, As′) em cm² com armadura dupla, 15 × 50."""
    d = 50.0 - d_l
    x = 0.448 * d
    rc = 0.68 * 15.0 * FCD * x
    comp = (1.4 * mk_tfcm * TF_CM - rc * (d - 0.4 * x)) / ((d - 4.1) * FYD)
    return rc / FYD + comp, comp


def _do_vao(mk_tfcm: float, **k):
    par = replace(_par_tqs(0.032), comprimida_fixa_d=True, **k)
    return dm.comprimida_na_conta_do_vao(0.15, 0.50, 0.043, -1.4 * mk_tfcm * TF_CM / 100.0, par, None, None, par.crit,
                                         None)


def test_v6_no_p7_as_duas_passadas():
    as1, comp1 = _a_mao(1421.0, 4.75)
    as2, comp2 = _a_mao(1421.0, 10.6)
    assert (as1, comp1) == (pytest.approx(12.11, abs=0.01), pytest.approx(1.92, abs=0.01))      # os do RELDTFPS
    assert (as2, comp2) == (pytest.approx(13.71, abs=0.01), pytest.approx(4.83, abs=0.01))
    a20, a25 = math.pi, math.pi * 6.25 / 4.0
    assert 4 * a20 > 0.97 * as1 > 5 * math.pi * 0.64 and 3 * a25 > 0.97 * as2 > 4 * a20
    assert _do_vao(1421.0) == pytest.approx(comp2, rel=2e-3)
    assert _do_vao(1421.0) == pytest.approx(4.83, abs=0.02)                          # RELDTFPS/RELGER do TQS
    # a bitola única do apoio (3 ø25, a do RELDTFNG) não entra nesta conta
    assert _do_vao(1421.0, bitola_d=25.0) == pytest.approx(comp2, rel=2e-3)


def test_tres_passadas_enquanto_o_cg_aumenta():
    # EST-OP-TRANS-16, Piso 2, V3 (Mk −1186,5): 5 ø16 (CG 7,3) → 4 ø20 (10,6) → 4 ø20: Asl 0,09; 1,16; 2,69
    assert _do_vao(1186.5) == pytest.approx(_a_mao(1186.5, 10.6)[1], rel=2e-3)
    assert _do_vao(1186.5) == pytest.approx(2.69, abs=0.02)


def test_fora_do_caso_fica_none():
    assert _do_vao(-1421.0) is None                                                  # positivo
    assert _do_vao(1421.0, escolha_direta_d=False) is None
    assert _do_vao(300.0) == 0.0                                                     # armadura simples: sem As′


def _sec(comp, do_vao):
    return SimpleNamespace(rotulo="Apoio P7", as_comp_vao=do_vao,
                           resultado=SimpleNamespace(as_comp=comp, armadura_dupla=comp > 0.0))


def test_comparador_usa_a_conta_do_vao():
    e, txt = cv._as_vao_com_comprimida_dos_apoios(2.10, None, _sec(4.39, 4.78))
    assert e == pytest.approx(4.78) and "D-2569" in txt
    assert cv._as_vao_com_comprimida_dos_apoios(2.10, None, _sec(4.39, None))[0] == pytest.approx(4.39)
    # a conta do vão sem As′ manda, mesmo com As′ no negativo final (RELDTFPS sem Asl)
    assert cv._as_vao_com_comprimida_dos_apoios(2.10, None, _sec(4.39, 0.0)) == (2.10, "")
    assert cv._as_vao_com_comprimida_dos_apoios(5.00, None, _sec(4.39, 4.78)) == (5.00, "")
