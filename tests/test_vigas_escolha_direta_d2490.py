"""D-2490 (VI.11c3d): no negativo, as barras do arranjo da altura útil são as da primeira linha da tabela de arranjos do
TQS (D-2435) cuja área cobre (1 − tolerância) da As calculada com o CG DELA MESMA (d′ = máx(CG; c + máx(φt; 6 mm) +
1 cm), D-2437), sem o laço do d′ da D-2311 que ia e voltava entre dois arranjos.

Caso da geometria especial (EST-OP-GEOMETRIA-2), Cobertura, V6 no apoio entre os vãos 1 e 2 (b × h = 15 × 50 cm, c = 3,
estribo ø5), C30 e CA-50 lidos em kgf/cm² (D-2429: fck = 29,42, fyk = 490,3 MPa), tolerância de 3 %. RELGER: vão 1 à
direita «As = 6.20 [3 B 16.0mm]» CG 5,5; vão 2 à esquerda «As = 6.42 [4 B 16.0mm]» CG 6,1. Conta à mão (NBR 6118:2023,
17.2.2: retângulo 0,8·x com 0,85·fcd; γc 1,4, γs 1,15, γf 1,4), kN e cm:
    fcd = 29,42/1,4/10 = 2,10143; fyd = 490,3/1,15/10 = 42,6348; 0,272·b·fcd·x² − 0,68·b·fcd·d·x + Md = 0;
    As = 0,68·b·fcd·x / fyd. CG pelas camadas da D-2424 (15 cm, largura interna 8): ø16 duas por camada
    (3·1,6 + 2·2 + 2 = 10,8 ≥ 8), 3 ø16: (2·4,3 + 1·7,9)/3 = 5,5; 4 ø16: (2·4,3 + 2·7,9)/4 = 6,1; ø20 uma por camada
    (2·2 + 2 + 2 = 8, não < 8), 2 ø20: (4,5 + 8,5)/2 = 6,5. Piso do d′: 3 + 0,6 + 1,0 = 4,6.
Lado esquerdo (vão 1), Mk = −74,7071 kN·m (o que dá As = 6,20 com d = 44,5):
    d′ 4,6 → As = 6,0435, 0,97·As = 5,8622: a 1.ª linha que passa disso é 3 ø16 = 6,0319; com o CG dela, d′ = 5,5 →
    As = 6,2000, 0,97·6,20 = 6,0140 ≤ 6,0319: fica 3 ø16, As = 6,20 (o RELGER).
Lado direito (vão 2), Mk = −75,8428 kN·m (o que dá As = 6,42 com d = 43,9):
    d′ 4,6 → As = 6,1480, 0,97·As = 5,9635: 3 ø16 (6,0319), d′ 5,5 → As = 6,3079, 0,97·As = 6,1187 > 6,0319: não;
    2 ø20 (6,2832), d′ 6,5 → As = 6,4973, 0,97·As = 6,3024 > 6,2832: não; 4 ø16 (8,0425), d′ 6,1 → As = 6,4200: fica
    4 ø16, As = 6,42 (o RELGER). Os dois lados com ø16: a bitola do apoio (D-2436) não muda nada.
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
MK_ESQ, MK_DIR = 74.7071, 75.8428


def _as_a_mao(mk: float, d: float, b: float = 15.0) -> float:
    a, bb, c = 0.272 * b * FCD, -0.68 * b * FCD * d, abs(mk) * 1.4 * 100.0
    x = (-bb - math.sqrt(bb * bb - 4.0 * a * c)) / (2.0 * a)
    return 0.68 * b * FCD * x / FYD


def _par(direta: bool = True, unica: bool = True, tol: float = 0.03):
    par = dm.ParametrosViga(fck=29.42, fyk=490.3, cobrimento=0.03, phi_estribo=5.0, phi_long=16.0)
    return replace(par, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), max_barras_d=4, espacamentos_tqs_d=True,
                   tabela_barras_d=dm.TABELA_BARRAS_TQS, tolerancia_barras_d=tol, bitola_unica_apoio_d=unica,
                   cg_minimo_d=0.01, escolha_direta_d=direta, negativo_por_lado=True)


def _lados(par):
    ap = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.85, 5.15), ApoioViga("P3", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.85, ap[0], ap[1]), VaoViga(2, 5.15, 9.9, ap[1], ap[2]))
    ent = VigaEntrada("V6", "V6", 0.15, 0.50, 10.0, ap, vaos)
    xs = (0.0, 2.5, 5.0, 5.0, 7.5, 10.0)
    ms = (0.0, 20.0, -MK_ESQ * 1.4, -MK_DIR * 1.4, 20.0, 0.0)
    esf = EsforcoViga("V6", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    return {s.rotulo: s.resultado.as_adotada for s in dm.dimensionar_viga(ent, esf, par).flexao_lados}


def test_contas_a_mao():
    assert _as_a_mao(MK_ESQ, 50.0 - 4.6) == pytest.approx(6.0435, abs=1e-3)
    assert _as_a_mao(MK_ESQ, 50.0 - 5.5) == pytest.approx(6.2000, abs=1e-3)
    assert _as_a_mao(MK_DIR, 50.0 - 5.5) == pytest.approx(6.3079, abs=1e-3)
    assert _as_a_mao(MK_DIR, 50.0 - 6.5) == pytest.approx(6.4973, abs=1e-3)
    assert _as_a_mao(MK_DIR, 50.0 - 6.1) == pytest.approx(6.4200, abs=1e-3)
    assert dm.cg_camadas_tqs(3, 16.0, 15.0, 3.0, 5.0, 19.0, 2.0) == pytest.approx(5.5)
    assert dm.cg_camadas_tqs(4, 16.0, 15.0, 3.0, 5.0, 19.0, 2.0) == pytest.approx(6.1)
    assert dm.cg_camadas_tqs(2, 20.0, 15.0, 3.0, 5.0, 19.0, 2.0) == pytest.approx(6.5)


def test_escolha_direta_barras_do_relger():
    par = _par()
    md_esq, md_dir = -MK_ESQ * 1.4, -MK_DIR * 1.4
    r, esc = dm._escolha_direta(0.15, 0.50, par.d_linha, md_esq, par, None, None, par.crit, None)
    assert esc == (3, 16.0)
    assert r.as_adotada == pytest.approx(_as_a_mao(MK_ESQ, 44.5), rel=2e-3)
    r, esc = dm._escolha_direta(0.15, 0.50, par.d_linha, md_dir, par, None, None, par.crit, None)
    assert esc == (4, 16.0)
    assert r.as_adotada == pytest.approx(_as_a_mao(MK_DIR, 43.9), rel=2e-3)


def test_escolha_direta_so_no_negativo():
    par = _par()
    assert dm._escolha_direta(0.15, 0.50, par.d_linha, MK_ESQ * 1.4, par, None, None, par.crit, None) is None
    assert dm._escolha_direta(0.15, 0.50, par.d_linha, -MK_ESQ * 1.4, _par(direta=False), None, None,
                              par.crit, None) is None


def test_bitola_imposta_pela_as_do_proprio_cg():
    par = replace(_par(), bitola_d=16.0)
    r, esc = dm._escolha_direta(0.15, 0.50, par.d_linha, -MK_DIR * 1.4, par, None, None, par.crit, None)
    assert esc == (4, 16.0)                                          # 3 ø16 não cobre 0,97·6,3079
    assert r.as_adotada == pytest.approx(_as_a_mao(MK_DIR, 43.9), rel=2e-3)


def test_lados_do_apoio_como_o_relger():
    lados = _lados(_par())
    assert lados["Apoio P2 (esq.)"] == pytest.approx(_as_a_mao(MK_ESQ, 44.5), rel=2e-3)     # 3 ø16, 6,20
    assert lados["Apoio P2 (dir.)"] == pytest.approx(_as_a_mao(MK_DIR, 43.9), rel=2e-3)     # 4 ø16, 6,42


def test_criterios_padrao():
    from estructo.criterios.catalogo.vigas import CRITERIOS
    por_chave = {c.chave: c for c in CRITERIOS}
    assert por_chave["vigas_d_escolha_direta"].padrao is True
    assert por_chave["vigas_d_bitola_unica_apoio"].padrao is True
    assert por_chave["vigas_d_tolerancia_barras"].padrao == pytest.approx(0.032)              # D-2491
