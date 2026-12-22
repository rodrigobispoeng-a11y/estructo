"""D-2491 (VI.11c3e): a tolerância da escolha das barras do negativo (D-2490) é sobre a ÁREA contra a As calculada com o
CG do próprio arranjo, e o limite do TQS fica entre 3,10 e 3,31 %: adotado 3,2 % (era 3 %).

Caso da obra-padrão (EST-OBRA-PADRAO), Tipo, V8 à direita do vão 1 (apoio P9; b × h = 15 × 50 cm, c = 3, estribo ø5),
C30 e CA-50 lidos em kgf/cm² (D-2429: fck = 29,42, fyk = 490,3 MPa). RELGER: «As = 6.23 [3 B 16.0mm]», CG 5,5. Conta à
mão (NBR 6118:2023, 17.2.2: retângulo 0,8·x com 0,85·fcd; γc 1,4, γs 1,15, γf 1,4), kN e cm:
    fcd = 29,42/1,4/10 = 2,10143; fyd = 490,3/1,15/10 = 42,6348; 0,272·b·fcd·x² − 0,68·b·fcd·d·x + Md = 0;
    As = 0,68·b·fcd·x / fyd. Mk = −75,0233 kN·m (o que dá As = 6,23 com d = 50 − 5,5 = 44,5).
    CG pelas camadas da D-2424 (largura interna 8 cm): 3 ø16 = (2·4,3 + 7,9)/3 = 5,5; 2 ø20 uma por camada = 6,5.
    Piso do d′ (D-2437): 3 + 0,6 + 1,0 = 4,6 → As = 6,0726; 2 ø16 = 4,0212 não passa de 0,968·6,0726 = 5,8782.
    3 ø16 = 6,0319, com o CG dela (d′ 5,5) As = 6,2300:
        3 %:   0,970·6,2300 = 6,0431 > 6,0319 → recusa; 2 ø20 (6,2832, d′ 6,5, As = 6,4163, 0,97·As = 6,2238) → 2 ø20;
        3,2 %: 0,968·6,2300 = 6,0306 ≤ 6,0319 → 3 ø16 (o RELGER, 3,18 % a menos).
    Vão 2 à esquerda (o outro lado do P9), «As = 6.04 [3 B 16.0mm]»: Mk = −73,0134 kN·m, 3 ø16 cobre com 3 % e 3,2 %;
    com 3 % a bitola maior do apoio (D-2436) levava os dois lados a 2 ø20; com 3,2 %, os dois com 3 ø16, como o TQS.
Por que não o momento resistente: na Cobertura V6 da geometria especial (apoio entre os vãos 1 e 2) o TQS recusa 4 ø16
à esquerda do vão 2 com MRd 2,80–2,88 % abaixo de Md e aceita 2 ø12,5 na Piso 1 V1 com 2,67–3,04 %; a área separa todos
os 277 negativos menos um (a ponta direita da Piso 1 V4, que outra regra explica). `tools/bench/tolerancia_barras_relger.py`.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

FCD = 29.42 / 1.4 / 10.0
FYD = 490.3 / 1.15 / 10.0
MK_ESQ, MK_DIR = 75.0233, 73.0134          # V8: à direita do vão 1 e à esquerda do vão 2 (apoio P9)


def _as_a_mao(mk: float, d: float, b: float = 15.0) -> float:
    a, bb, c = 0.272 * b * FCD, -0.68 * b * FCD * d, abs(mk) * 1.4 * 100.0
    x = (-bb - math.sqrt(bb * bb - 4.0 * a * c)) / (2.0 * a)
    return 0.68 * b * FCD * x / FYD


def _par(tol: float):
    par = dm.ParametrosViga(fck=29.42, fyk=490.3, cobrimento=0.03, phi_estribo=5.0, phi_long=16.0)
    return replace(par, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), max_barras_d=4, espacamentos_tqs_d=True,
                   tabela_barras_d=dm.TABELA_BARRAS_TQS, tolerancia_barras_d=tol, bitola_unica_apoio_d=True,
                   cg_minimo_d=0.01, escolha_direta_d=True, negativo_por_lado=True)


def test_contas_a_mao():
    assert _as_a_mao(MK_ESQ, 50.0 - 4.6) == pytest.approx(6.0726, abs=1e-3)
    assert _as_a_mao(MK_ESQ, 50.0 - 5.5) == pytest.approx(6.2300, abs=1e-3)
    assert _as_a_mao(MK_ESQ, 50.0 - 6.5) == pytest.approx(6.4163, abs=1e-3)
    assert _as_a_mao(MK_DIR, 50.0 - 5.5) == pytest.approx(6.0400, abs=1e-3)
    a3 = 3 * math.pi * 1.6 ** 2 / 4.0
    assert a3 == pytest.approx(6.0319, abs=1e-4)
    assert 0.968 * _as_a_mao(MK_ESQ, 44.5) <= a3 < 0.970 * _as_a_mao(MK_ESQ, 44.5)


@pytest.mark.parametrize("tol, barras", [(0.03, (2, 20.0)), (0.032, (3, 16.0))])
def test_tipo_v8_p9_como_o_relger(tol, barras):
    par = _par(tol)
    _r, esc = dm._escolha_direta(0.15, 0.50, par.d_linha, -MK_ESQ * 1.4, par, None, None, par.crit, None)
    assert esc == barras


def test_lados_do_p9_com_3_2():
    ap = (ApoioViga("P5", PILAR, -0.1, 0.1), ApoioViga("P9", PILAR, 4.85, 5.15), ApoioViga("P13", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.85, ap[0], ap[1]), VaoViga(2, 5.15, 9.9, ap[1], ap[2]))
    ent = VigaEntrada("V8", "V8", 0.15, 0.50, 10.0, ap, vaos)
    xs = (0.0, 2.5, 5.0, 5.0, 7.5, 10.0)
    ms = (0.0, 20.0, -MK_ESQ * 1.4, -MK_DIR * 1.4, 20.0, 0.0)
    esf = EsforcoViga("V8", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    lados = {s.rotulo: s.resultado.as_adotada for s in dm.dimensionar_viga(ent, esf, _par(0.032)).flexao_lados}
    assert lados["Apoio P9 (esq.)"] == pytest.approx(_as_a_mao(MK_ESQ, 44.5), rel=2e-3)     # 3 ø16, 6,23
    assert lados["Apoio P9 (dir.)"] == pytest.approx(_as_a_mao(MK_DIR, 44.5), rel=2e-3)     # 3 ø16, 6,04
