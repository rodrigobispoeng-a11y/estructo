"""D-2436 (VI.11c2z): no negativo de um apoio com vão dos dois lados, o arranjo da altura útil (D-2311/D-2424/D-2435)
usa uma bitola só nos dois lados, a maior das duas escolhas, e cada lado o seu número de barras, como o RELGER do TQS V26
(mesma bitola e mesmo «Esp,bar» nos dois lados de todos os apoios com dois vãos da obra-padrão e da geometria especial).

Caso da obra-padrão, Tipo, V4 no P10 (b × h = 15 × 50 cm), C30 e CA-50 lidos em kgf/cm² (D-2429: fck = 29,42, fyk = 490,3
MPa), tolerância de 3 % na área. RELGER: vão 1 à direita «As = 4.13 [2 B 16.0mm]» CG 4,3; vão 2 à esquerda «As = 4.72
[3 B 16.0mm]» CG 5,5. Conta à mão (NBR 6118:2023, 17.2.2: retângulo 0,8·x com 0,85·fcd; γc 1,4, γs 1,15, γf 1,4), kN e cm:
    fcd = 29,42/1,4/10 = 2,10143; fyd = 490,3/1,15/10 = 42,6348; d′ inicial = 3 + 0,5 + 1,6/2 = 4,3 → d = 45,7
    0,272·b·fcd·x² − 0,68·b·fcd·d·x + Md = 0;  As = 0,68·b·fcd·x / fyd
Lado esquerdo do P10 (vão 1), Mk = −52,9559 kN·m: d = 45,7 → As = 4,0973; 0,97·4,0973 = 3,9744 → na tabela, 3 ø12,5 =
    3,6816 não, 2 ø16 = 4,0212 sim → CG 4,3 → fica: 2 ø16, As = 4,0973 (escolha: ø16)
Lado direito (vão 2), Mk = −58,5664 kN·m (o Mk que dá As = 4,72 com d = 44,5):
    d = 45,7 → As = 4,5721; 0,97·4,5721 = 4,4350 → 2 ø16 = 4,0212 não, 4 ø12,5 = 4,9087 sim; 4 ø12,5 em 15 cm (D-2424:
    2·1,25 + 2 + 2 = 6,5 < 8, três 9,75), 2 + 2, CG = (2·4,125 + 2·(4,125 + 1,25 + 2,0))/4 = 5,75 → d = 44,25 →
    As = 4,7521; 0,97·4,7521 = 4,6095 ≤ 4,9087: fica (escolha: ø12,5)
Bitola do apoio = a maior, ø16. Lado direito refeito com ø16: As = 4,5721 → n = ⌈4,4350/2,0106⌉ = 3 → 3 ø16, 2 + 1,
    CG = (2·4,3 + 1·(4,3 + 1,6 + 2,0))/3 = 5,5 → d = 44,5 → As = 4,7200; 0,97·4,72 = 4,5784 → n = ⌈2,277⌉ = 3: fica
    → 3 ø16, As = 4,7200 (o RELGER). O lado esquerdo continua 2 ø16, As = 4,0973.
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
MK_ESQ, MK_DIR = 52.9559, 58.5664


def _as_a_mao(mk: float, d: float, b: float = 15.0) -> float:
    a, bb, c = 0.272 * b * FCD, -0.68 * b * FCD * d, abs(mk) * 1.4 * 100.0
    x = (-bb - math.sqrt(bb * bb - 4.0 * a * c)) / (2.0 * a)
    return 0.68 * b * FCD * x / FYD


def _par(unica: bool = True, tol: float = 0.03):
    par = dm.ParametrosViga(fck=29.42, fyk=490.3, cobrimento=0.03, phi_estribo=5.0, phi_long=16.0)
    return replace(par, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), max_barras_d=4, espacamentos_tqs_d=True,
                   tabela_barras_d=dm.TABELA_BARRAS_TQS, tolerancia_barras_d=tol, bitola_unica_apoio_d=unica,
                   negativo_por_lado=True)


def _lados(par):
    # P10 de 30 cm (a = mín(0,15; 0,3·0,50) = 0,15): os dois eixos efetivos no centro, com o salto do momento do pilar;
    # cada lado lê o seu limite (D-2316)
    ap = (ApoioViga("P5", PILAR, -0.1, 0.1), ApoioViga("P10", PILAR, 4.85, 5.15), ApoioViga("P15", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.85, ap[0], ap[1]), VaoViga(2, 5.15, 9.9, ap[1], ap[2]))
    ent = VigaEntrada("V4", "V4", 0.15, 0.50, 10.0, ap, vaos)
    xs = (0.0, 2.5, 5.0, 5.0, 7.5, 10.0)
    ms = (0.0, 20.0, -MK_ESQ * 1.4, -MK_DIR * 1.4, 20.0, 0.0)
    esf = EsforcoViga("V4", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    return {s.rotulo: s.resultado.as_adotada for s in dm.dimensionar_viga(ent, esf, par).flexao_lados}


def test_contas_a_mao():
    assert _as_a_mao(MK_ESQ, 45.7) == pytest.approx(4.0973, abs=1e-3)
    assert _as_a_mao(MK_DIR, 45.7) == pytest.approx(4.5721, abs=1e-3)
    assert _as_a_mao(MK_DIR, 44.5) == pytest.approx(4.7200, abs=1e-3)
    assert _as_a_mao(MK_DIR, 44.25) == pytest.approx(4.7521, abs=1e-3)


def test_bitola_imposta_so_o_numero_de_barras():
    par = replace(_par(), bitola_d=16.0)
    assert dm.barras_do_arranjo(4.5721, 0.15, par) == (3, 16.0)
    assert dm.barras_do_arranjo(4.0973, 0.15, par) == (2, 16.0)
    assert dm.barras_do_arranjo(1.0, 0.15, par) == (2, 16.0)               # no mínimo 2
    assert dm.barras_do_arranjo(4.5721, 0.15, _par()) == (4, 12.5)         # livre: a tabela


def test_lados_do_apoio_com_a_mesma_bitola_como_o_relger():
    lados = _lados(_par())
    assert lados["Apoio P10 (esq.)"] == pytest.approx(_as_a_mao(MK_ESQ, 45.7), rel=2e-3)     # 2 ø16, 4,10
    assert lados["Apoio P10 (dir.)"] == pytest.approx(_as_a_mao(MK_DIR, 44.5), rel=2e-3)     # 3 ø16, 4,72


def test_desligado_cada_lado_com_a_sua():
    lados = _lados(_par(unica=False))
    assert lados["Apoio P10 (esq.)"] == pytest.approx(_as_a_mao(MK_ESQ, 45.7), rel=2e-3)     # 2 ø16
    assert lados["Apoio P10 (dir.)"] == pytest.approx(_as_a_mao(MK_DIR, 44.25), rel=2e-3)    # 4 ø12,5, 4,75


def test_criterios_padrao():
    from estructo.criterios.catalogo.vigas import CRITERIOS
    por_chave = {c.chave: c for c in CRITERIOS}
    # D-2490 (22/12): ligado com a escolha direta, e a tolerância de 3 % (a conta à mão acima usa 3 %)
    assert por_chave["vigas_d_bitola_unica_apoio"].padrao is True
    assert por_chave["vigas_d_tolerancia_barras"].padrao == pytest.approx(0.032)               # D-2491
