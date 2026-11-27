"""V.6c4b2: peças do reforço do furo e o detalhe (exemplo V5 do escritório, 18/11/2026; hipóteses na D-416).

Mesmo caso do V.6c4b1 (biapoiada de 5 m, 20 × 50, C25, CA-50, c = 2,5 cm, φt 5, q = 20 kN/m; abertura de 30 × 15 cm
com centro em s = 1,5 m e topo a 17,5 cm do topo; banzos hs = hi = 17,5 cm), cuja armadura à mão é As,long = 2,343 cm²
(banzo de baixo, tracionado), Asw = 2,052 (cima) e 2,118 (baixo) cm²/m e suspensão 0,529 cm² de cada lado numa faixa
de 17,5 cm.

Oráculo à mão das peças:
- barras de baixo: com φ8 (A1 = 0,5027 cm²) seriam ⌈2,343/0,5027⌉ = 5 numa camada, mais que 4, então a bitola sobe
  (D-554 item 20, Eng. Rodrigo, 27/11/2026: «aumente a bitola nesse caso»; antes 5 φ8, C = 88): φ10 (A1 = 0,7854),
  n = ⌈2,343/0,7854⌉ = ⌈2,983⌉ = 3; boa aderência (17,5 cm do fundo, ≤ 30 cm, 9.3.1); fctd = 0,21·25^(2/3)/1,4 =
  1,2825 MPa, fbd = 2,25·1,2825 = 2,8856 MPa (9.3.2.1), ℓb = 10/4·434,78/2,8856 = 376,7 mm; ℓb,nec =
  37,67·2,343/(3·0,7854) = 37,46 cm ≥ ℓb,mín = máx(11,3; 10; 10) → 38 cm de cada lado; C = 30 + 2·38 = 106;
- barras de cima φ8: 2 (banzo comprimido, construtivas); a 32,5 cm do fundo, má aderência (> 30 cm, 9.3.1):
  ℓb = 30,13/0,7 = 43,04 cm, As,calc = As,ef → 44 cm de cada lado; C = 30 + 88 = 118;
- estribos dos banzos φ5 (A1 = 0,19635): n = máx(⌊30/15⌋ + 1 = 3; ⌈2,118·0,30/0,3927⌉ = 2) = 3 em cada banzo,
  b × h = (20 − 5) × ⌊17,5 − 5⌋ = 15 × 12;
- suspensão φ5 de 2 ramos: ⌈0,529/0,3927⌉ = 2 de cada lado → 4, com a forma dos estribos da viga (15 × 45);
- estribos da viga interrompidos de 1,5 − 0,15 − 0,175 = 1,175 a 1,825 m.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import FuroNaViga
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga

FURO = FuroNaViga("F1", 1.5, 0.30, 0.15, 0.175)


def _caso(furo=FURO):
    v = replace(_viga([0.0, 5.0]), furos=(furo,))
    res = dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 5.0),)), _par())
    return res, am.armar_viga(res)


@pytest.fixture(scope="module")
def caso():
    return _caso()


def test_barras_acima_e_abaixo_do_furo(caso):
    _res, arm = caso
    (f,) = arm.furos
    inf, sup = f.peca("inf", "barra"), f.peca("sup", "barra")
    assert (inf.qtd, inf.phi, inf.ancoragem, inf.comprimento) == (3, 10.0, 38, 106)
    assert (sup.qtd, sup.phi, sup.ancoragem, sup.comprimento) == (2, 8.0, 44, 118)


def test_estribos_dos_banzos_e_de_suspensao(caso):
    _res, arm = caso
    (f,) = arm.furos
    for papel in ("sup", "inf"):
        e = f.peca(papel, "estribo")
        assert (e.qtd, e.phi, e.b, e.h) == (3, 5.0, 15.0, 12)
    s = f.peca("suspensao", "estribo")
    assert (s.qtd, s.phi, s.b, s.h) == (4, 5.0, 15.0, 45.0)
    assert f.faixa == pytest.approx(17.5)


def test_estribos_da_viga_interrompidos_no_furo(caso):
    _res, arm = caso
    r0, r1 = arm.furos[0].regiao
    assert (r0, r1) == (pytest.approx(1.175), pytest.approx(1.825))
    viga = [e for e in arm.estribos if not e.suspensao]
    assert len(viga) == 2
    assert all(e.s1 <= r0 + 1e-9 or e.s0 >= r1 - 1e-9 for e in viga)
    for e in viga:
        assert e.qtd == max(1, -(-round((e.s1 - e.s0) * 100, 6) // e.s))


def test_numeracao_depois_das_pecas_da_viga(caso):
    _res, arm = caso
    nv = max(arm.marca(p) for p in [*arm.barras, *arm.estribos])
    marcas = [arm.marca(p) for p in arm.furos[0].pecas]
    assert sorted(marcas) == list(range(nv + 1, nv + 1 + len(marcas)))
    assert {p.marca for p in arm.posicoes()} >= set(marcas)


def test_furo_que_dispensa_leva_reforco_construtivo():
    """D-416 (o F11 de ø10 do V5 dispensa a 13.2.5.1 e tem o Det. F11): furo circular ø10 com o topo a 20 cm. Oráculo
    à mão: barras construtivas 2 φ8 em cima e 2 embaixo, As,calc = As,ef; a de cima a 50 − 20 = 30 cm do fundo e a de
    baixo a 20 cm, as duas em boa aderência (≤ 30 cm, 9.3.1): ℓb = 30,13 cm → 31 de cada lado, C = 10 + 62 = 72; sem
    estribos de banzo (a = 10 < 15, como o F11); 1 estribo de suspensão de cada lado (15 × 45), faixa máx(mín(20;
    20); 10) = 20 cm. Com o critério desligado, nada."""
    _res, arm = _caso(FuroNaViga("F2", 2.5, 0.10, 0.10, 0.20, circular=True))
    (f,) = arm.furos
    for papel in ("sup", "inf"):
        b = f.peca(papel, "barra")
        assert (b.qtd, b.phi, b.ancoragem, b.comprimento) == (2, 8.0, 31, 72)
        assert f.peca(papel, "estribo") is None
    s = f.peca("suspensao", "estribo")
    assert (s.qtd, s.b, s.h) == (2, 15.0, 45.0)
    assert f.faixa == pytest.approx(20.0)
    v = replace(_viga([0.0, 5.0]), furos=(FuroNaViga("F2", 2.5, 0.10, 0.10, 0.20, circular=True),))
    res = dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 5.0),)), _par())
    assert am.armar_viga(res, replace(am.ParametrosArmacao(), reforcar_furo_dispensado=False)).furos == []


def test_detalhe_e_corte_do_furo_no_desenho(caso):
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import saida_folha as sf
    res, arm = caso
    textos = {e.dxf.text for e in sf.dxf_da_vista(vd.documento(res, arm)).modelspace().query("TEXT")}
    assert {"Ver Det. F1", "Det. F1", "Corte F1"} <= textos
