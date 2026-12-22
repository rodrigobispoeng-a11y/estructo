"""D-2435 (VI.11c2y): no arranjo da altura útil (D-2311/D-2424), as barras pela tabela de arranjos do CAD/Vigas do TQS,
a primeira na ordem da tabela com área ≥ (1 − 2,5 %)·As, no lugar da bitola de menor área.

Casos da obra-padrão, Tipo, b × h = 15 × 50 cm, C30 e CA-50 lidos em kgf/cm² (D-2429: fck = 29,42, fyk = 490,3 MPa),
negativos (face de cima). Conta à mão (NBR 6118:2023, 17.2.2: retângulo 0,8·x com 0,85·fcd; γc 1,4, γs 1,15,
γf 1,4), em kN e cm:
    fcd = 29,42/1,4/10 = 2,10143; fyd = 490,3/1,15/10 = 42,6348
    0,272·b·fcd·x² − 0,68·b·fcd·d·x + Md = 0;  As = 0,68·b·fcd·x / fyd;  d′ fixo = 3 + 0,5 + 1,6/2 = 4,3

V8 no P9, vão 2 à esquerda, Mk = −73,0105 kN·m (RELGER: «As = 6.04 [3 B 16.0mm]», CG 5,5):
    d = 45,7 → As = 5,8398; 0,975·5,8398 = 5,6938 → na tabela, 4 ø12,5 = 4,909 não; 3 ø16 = 6,0319 sim
    3 ø16 em 15 cm (D-2424): 2 + 1, CG = (2·4,3 + 1·(4,3 + 1,6 + 2,0))/3 = 5,5 → d = 44,5 → As = 6,0397;
    0,975·6,0397 = 5,8887 ≤ 6,0319: fica 3 ø16 → As = 6,0397
    Menor área (o «não», até 4 barras por face): para 6,0397, ø8 pede 13, ø10 8, ø12,5 5 (mais de 4), ø16 4 (8,04) e
    ø20 2 (6,28): 2 ø20, que em 15 cm vão uma por camada (2·2,0 + 2 + 2 = 8, não < 8), CG = (4,5 + 8,5)/2 = 6,5 →
    d = 43,5 → As = 6,2187 (2 ø20 continua)
V4 no P9, vão 1 à direita, Mk = −52,9559 kN·m (RELGER: «As = 4.13 [2 B 16.0mm]», CG 4,3):
    d = 45,7 → As = 4,0973; 0,975·4,0973 = 3,9949 → 3 ø12,5 = 3,6816 não; 2 ø16 = 4,0212 sim → CG 4,3 → As = 4,0973
    Sem a tolerância: 2 ø16 < 4,0973 → 4 ø12,5 = 4,9087, 2 + 2 (ø12,5: 2·1,25 + 2 + 2 = 6,5 < 8; três: 9,75),
    CG = (2·4,125 + 2·(4,125 + 1,25 + 2,0))/4 = 5,75 → d = 44,25 → As = 4,2553
V6 no P6 da geometria especial (Tipo, vão 1 à direita), Mk = −94,05 kN·m (RELGER: «As = 9.00 [3 B 20.0mm]», CG 8,5):
    d = 45,7 → As = 7,8234 → 4 ø16 = 8,0425 (2 + 2, CG 6,1) → d = 43,9 → As = 8,2763; 0,975·8,2763 = 8,0694 > 8,0425
    → 3 ø20 = 9,4248, uma por camada (D-2424), CG = (4,5 + 8,5 + 12,5)/3 = 8,5 → d = 41,5 → As = 8,9918 (x/d = 0,431);
    0,975·8,9918 ≤ 9,4248: fica. Com 3 % (0,97·8,2763 = 8,0280 ≤ 8,0425) ficaria 4 ø16 e 8,2763 (8 % abaixo do TQS)
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm

FCD = 29.42 / 1.4 / 10.0
FYD = 490.3 / 1.15 / 10.0


def _as_a_mao(mk: float, d: float, b: float = 15.0) -> float:
    a, bb, c = 0.272 * b * FCD, -0.68 * b * FCD * d, abs(mk) * 1.4 * 100.0
    x = (-bb - math.sqrt(bb * bb - 4.0 * a * c)) / (2.0 * a)
    return 0.68 * b * FCD * x / FYD


def _par(tabela: bool = True, tol: float = 0.025):
    par = dm.ParametrosViga(fck=29.42, fyk=490.3, cobrimento=0.03, phi_estribo=5.0, phi_long=16.0)
    return replace(par, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), max_barras_d=4, espacamentos_tqs_d=True,
                   tabela_barras_d=dm.TABELA_BARRAS_TQS if tabela else (), tolerancia_barras_d=tol)


def _flexao(mk: float, par):
    return dm._flexao_pelo_arranjo(0.15, 0.50, par.d_linha, -mk * 1.4, par, None, None, par.crit, None)


def test_contas_a_mao():
    assert _as_a_mao(73.0105, 45.7) == pytest.approx(5.8398, abs=1e-3)
    assert _as_a_mao(73.0105, 44.5) == pytest.approx(6.0397, abs=1e-3)
    assert _as_a_mao(73.0105, 43.5) == pytest.approx(6.2187, abs=1e-3)
    assert _as_a_mao(52.9559, 45.7) == pytest.approx(4.0973, abs=1e-3)
    assert _as_a_mao(52.9559, 44.25) == pytest.approx(4.2553, abs=1e-3)


def test_tabela_tres_16_como_o_relger():
    assert dm.barras_do_arranjo(5.8398, 0.15, _par()) == (3, 16.0)
    assert _flexao(73.0105, _par()).as_adotada == pytest.approx(_as_a_mao(73.0105, 44.5), rel=2e-3)      # 6,04


def test_menor_area_sem_o_criterio():
    assert _flexao(73.0105, _par(tabela=False, tol=0.0)).as_adotada == pytest.approx(_as_a_mao(73.0105, 43.5),
                                                                                    rel=2e-3)


def test_tolerancia_dois_16_como_o_relger():
    assert dm.barras_do_arranjo(4.0973, 0.15, _par()) == (2, 16.0)
    assert _flexao(52.9559, _par()).as_adotada == pytest.approx(_as_a_mao(52.9559, 45.7), rel=2e-3)      # 4,10
    assert dm.barras_do_arranjo(4.0973, 0.15, _par(tol=0.0)) == (4, 12.5)
    assert _flexao(52.9559, _par(tol=0.0)).as_adotada == pytest.approx(_as_a_mao(52.9559, 44.25), rel=2e-3)


def test_tolerancia_recusa_os_quatro_16_do_v6():
    assert _as_a_mao(94.05, 45.7) == pytest.approx(7.8234, abs=1e-3)
    assert _as_a_mao(94.05, 43.9) == pytest.approx(8.2763, abs=1e-3)
    assert _as_a_mao(94.05, 41.5) == pytest.approx(8.9918, abs=1e-3)
    assert _flexao(94.05, _par()).as_adotada == pytest.approx(_as_a_mao(94.05, 41.5), rel=2e-3)            # 9,00
    assert _flexao(94.05, _par(tol=0.03)).as_adotada == pytest.approx(_as_a_mao(94.05, 43.9), rel=2e-3)


def test_tabela_em_ordem_de_area():
    areas = [n * math.pi * (phi / 20.0) ** 2 for n, phi in dm.TABELA_BARRAS_TQS]
    assert areas == sorted(areas)


def test_criterios_padrao():
    from estructo.criterios.catalogo.vigas import CRITERIOS
    por_chave = {c.chave: c for c in CRITERIOS}
    assert por_chave["vigas_d_tabela_barras_tqs"].padrao is True
    assert por_chave["vigas_d_tolerancia_barras"].padrao == pytest.approx(0.032)       # D-2491 (era 2,5 %; 3 % na D-2490)
