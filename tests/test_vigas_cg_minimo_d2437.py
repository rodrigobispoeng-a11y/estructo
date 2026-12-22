"""D-2437 (VI.11c3a): no cálculo do negativo, d′ = máx(CG do arranjo; c + máx(φt; 6 mm) + 1,0 cm), como o CAD/Vigas
do TQS.

O RELGER lista o CG do arranjo das barras, mas a linha neutra («L.NEUTRA» do FLEXNG) e a As saem com d′ = 4,6 cm sempre
que o CG fica abaixo disso (cobrimento 3 cm e estribo ø5: 3 + 0,6 + 1,0; na obra com 2 cm, 3,60 com ø5, 3,63 com
ø6,3 e 3,80 com ø8). Casos da obra-padrão, b × h = 15 × 50 cm,
C30 e CA-50 lidos em kgf/cm² (D-2429: fck = 29,42, fyk = 490,3 MPa), negativos (face de cima). Conta à mão (NBR
6118:2023, 17.2.2: retângulo 0,8·x com 0,85·fcd; γc 1,4, γs 1,15, γf 1,4), em kN e cm:
    fcd = 29,42/1,4/10 = 2,10143; fyd = 490,3/1,15/10 = 42,6348; k = 0,68·b·fcd = 21,4346 kN/cm
    k·x·(d − 0,4·x) = Md;  As = k·x / fyd

Piso 2, V5 no P7 (vão 1 à direita), M = 365,50 tf·cm (FLEXNG) → Mk = 365,50·9,80665/100 = 35,8433 kN·m,
Md = 50,1806 kN·m = 5018,06 kN·cm; RELGER «2 B 16.0mm», CG 4,3; FLEXNG «L.NEUTRA DIR. = 5.415 CM»:
    d = 50 − 4,3 = 45,7 → 8,57384·x² − 979,56·x + 5018,06 = 0 → x = 5,376 (≠ 5,415)
    d = 50 − 4,6 = 45,4 → 8,57384·x² − 973,13·x + 5018,06 = 0 → x = 5,415 (= TQS) → As = 21,4346·5,415/42,6348 = 2,7224
    (o RELGER dá 2,76: + 0,045 do ΔAsl de torção da face de cima, D-2411, somado só na comparação; o ø16 vem do
    apoio, D-2436: o vão 2 pede 4,12)
Tipo, V4 no P9 (vão 1 à direita), Mk = −52,9559 kN·m (RELGER «As = 4.13 [2 B 16.0mm]», CG 4,3): as barras saem
pelo CG (D-2435: d = 45,7 → As = 4,0973; 0,975·4,0973 = 3,9949 ≤ 2 ø16 = 4,0212, CG 4,3) e só a As final usa o piso:
    d = 45,4 → As = 4,1290 → 4,13 (= TQS). Escolher as barras com o piso (As 4,1290: 0,975·4,1290 = 4,0258 > 4,0212)
    daria 4 ø12,5 (CG 5,75, As 4,2553), longe do TQS.
Com o CG acima do piso: Piso 2, V5 vão 4 à esquerda, 3 ø12,5, CG 5,2 (M = 459,80 tf·cm, LN 7,015): o piso não
muda nada (d = 44,8 → x = 7,013).
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm

FCD = 29.42 / 1.4 / 10.0
FYD = 490.3 / 1.15 / 10.0
K = 0.68 * 15.0 * FCD


def _x_a_mao(md_kncm: float, d: float) -> float:
    a, b, c = 0.4 * K, -K * d, md_kncm
    return (-b - math.sqrt(b * b - 4.0 * a * c)) / (2.0 * a)


def _par(cg_minimo: float = 0.010):
    par = dm.ParametrosViga(fck=29.42, fyk=490.3, cobrimento=0.03, phi_estribo=5.0, phi_long=16.0)
    return replace(par, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), max_barras_d=4, espacamentos_tqs_d=True,
                   tabela_barras_d=dm.TABELA_BARRAS_TQS, tolerancia_barras_d=0.025, cg_minimo_d=cg_minimo)


def _flexao(mk_knm: float, par):
    return dm._flexao_pelo_arranjo(0.15, 0.50, par.d_linha, -mk_knm * 1.4, par, None, None, par.crit, None)


MK_V5 = 365.50 * 9.80665 / 100.0          # kN·m


def test_contas_a_mao():
    md = MK_V5 * 1.4 * 100.0
    assert md == pytest.approx(5018.06, abs=0.05)
    assert _x_a_mao(md, 45.7) == pytest.approx(5.376, abs=2e-3)
    assert _x_a_mao(md, 45.4) == pytest.approx(5.415, abs=2e-3)            # «L.NEUTRA» do FLEXNG
    assert K * _x_a_mao(md, 45.4) / FYD == pytest.approx(2.7224, abs=1e-3)
    assert _x_a_mao(459.80 * 9.80665 * 1.4, 44.8) == pytest.approx(7.015, abs=5e-3)


def _par_p7(cg_minimo: float = 0.010):
    """No P7 o TQS põe ø16 nos dois lados do apoio (D-2436; o vão 2 pede 4,12): a bitola imposta como no apoio."""
    return replace(_par(cg_minimo), bitola_d=16.0)


def test_piso_do_cg_como_o_flexng():
    r = _flexao(MK_V5, _par_p7())
    assert dm.barras_do_arranjo(r.as_adotada, 0.15, _par_p7()) == (2, 16.0)    # o arranjo do RELGER (CG 4,3)
    assert r.as_adotada == pytest.approx(K * _x_a_mao(MK_V5 * 140.0, 45.4) / FYD, rel=2e-3)    # 2,72


def test_sem_o_criterio_fica_o_cg_do_arranjo():
    r = _flexao(MK_V5, _par_p7(0.0))
    assert r.as_adotada == pytest.approx(K * _x_a_mao(MK_V5 * 140.0, 45.7) / FYD, rel=2e-3)    # 2,70


def test_cg_acima_do_piso_nao_muda():
    mk = 459.80 * 9.80665 / 100.0
    com, sem = _flexao(mk, _par()), _flexao(mk, _par(0.0))
    assert dm.barras_do_arranjo(com.as_adotada, 0.15, _par()) == (3, 12.5)
    assert com.as_adotada == pytest.approx(sem.as_adotada, rel=1e-9)
    assert com.as_adotada == pytest.approx(K * _x_a_mao(mk * 140.0, 44.8) / FYD, rel=2e-3)


def test_barras_pelo_cg_e_as_pelo_piso():
    a, b, c = 0.272 * 15.0 * FCD, -0.68 * 15.0 * FCD * 45.4, 52.9559 * 140.0
    as_piso = 0.68 * 15.0 * FCD * (-b - math.sqrt(b * b - 4.0 * a * c)) / (2.0 * a) / FYD
    assert as_piso == pytest.approx(4.1290, abs=1e-3)
    r = _flexao(52.9559, _par())
    assert r.d_linha == pytest.approx(4.6)
    assert r.as_adotada == pytest.approx(as_piso, rel=2e-3)                 # 4,13 do RELGER
    assert _flexao(52.9559, _par(0.0)).as_adotada == pytest.approx(4.0973, abs=2e-3)


def test_positivo_fica_com_o_cg():
    """Só o negativo: no positivo (face de baixo) o FLEXPS do TQS não lista a linha neutra para conferir."""
    par = _par()
    com = dm._flexao_pelo_arranjo(0.15, 0.50, par.d_linha, 30.0 * 1.4, par, None, None, par.crit, None)
    sem = dm._flexao_pelo_arranjo(0.15, 0.50, par.d_linha, 30.0 * 1.4, _par(0.0), None, None, par.crit, None)
    assert com.d_linha < 4.6
    assert com.as_adotada == pytest.approx(sem.as_adotada, rel=1e-12)


def test_estribo_maior_sobe_o_piso():
    """Estribo ø8 (obra com c = 2 cm, V320 do TQS V22: d′ 3,80 = 2 + 0,8 + 1,0); ø5 conta como 6 mm."""
    par = replace(_par(), cobrimento=0.02, phi_estribo=8.0)
    r = dm._flexao_pelo_arranjo(0.15, 0.50, par.d_linha, -30.0 * 1.4, par, None, None, par.crit, None)
    assert r.d_linha == pytest.approx(3.8)
    par5 = replace(_par(), cobrimento=0.02)
    assert dm._flexao_pelo_arranjo(0.15, 0.50, par5.d_linha, -30.0 * 1.4, par5, None, None, par5.crit,
                                   None).d_linha == pytest.approx(3.6)
