"""P.12e5: furo de viga do edifício num trecho em que o momento muda de sinal.

Mesma viga do V.6c4b2 (biapoiada de 5 m, 20 × 50, C25, CA-50, c = 2,5 cm, φt 5; abertura de 30 × 15 cm em s = 1,5 m com o
topo a 17,5 cm, banzos de 17,5 cm), com o diagrama de q = 20 kN/m e o mesmo diagrama com o sinal trocado (por exemplo,
vento nos dois sentidos).

Oráculo à mão (o do `test_calculadora_furo_viga_p12e2`):
- Md = ±55,275 kN·m e Vd = 23 kN no trecho: N = 5527,5/32,5 = 170,08 kN com os dois sinais, As,long = 2,343 cm² junto ao
  furo no banzo tracionado, que ora é o de baixo, ora o de cima;
- embaixo 3 φ10, 38 cm além do furo (C = 106); em cima 3 φ10 com má aderência (32,5 cm do fundo): ℓb,nec =
  37,46/0,7 = 53,5 → 54 cm, C = 30 + 108 = 138. Só com o maior |Md|, em cima ficavam 2 φ8 construtivos (1,0 cm²).
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas import furos as fur
from estructo.vigas.entrada import FuroNaViga
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga
from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga

FURO = FuroNaViga("F1", 1.5, 0.30, 0.15, 0.175)


def _caso(q_mais, q_menos, furo=FURO):
    d, o = _biapoiada(q_mais, 5.0), _biapoiada(q_menos, 5.0)
    neg = DiagramaViga("ELU2", ELU, o.x, tuple(-m for m in o.m), tuple(-v for v in o.v))
    v = replace(_viga([0.0, 5.0]), furos=(furo,))
    res = dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, (d, neg)), _par())
    return res, am.armar_viga(res)


def test_reforco_cobre_os_dois_sinais():
    res, arm = _caso(20.0, 20.0)
    (f,) = res.furos
    assert f.zona == fur.ALTERNA and f.resiste and len(f.armaduras) == 2
    assert {a.tracionado_embaixo for a in f.armaduras} == {True, False}
    for a in f.armaduras:
        assert a.n == pytest.approx(170.08, abs=0.05) and a.as_long == pytest.approx(2.343, abs=0.002)
    (peca,) = arm.furos
    inf, sup = peca.peca("inf", "barra"), peca.peca("sup", "barra")
    assert (inf.qtd, inf.phi, inf.comprimento) == (3, 10.0, 106)
    assert (sup.qtd, sup.phi, sup.comprimento) == (3, 10.0, 138)
    ok, linhas = fur.relatorio(f)
    assert ok and sum("Esforços no trecho" in t for t in linhas) == 2 and any("muda de sinal" in t for t in linhas)


def test_sinal_unico_nao_muda():
    res = dm.dimensionar_viga(replace(_viga([0.0, 5.0]), furos=(FURO,)),
                              EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 5.0),)), _par())
    assert res.furos[0].oposta is None and res.furos[0].armaduras == (res.furos[0].armadura,)
    sup = am.armar_viga(res).furos[0].peca("sup", "barra")
    assert (sup.qtd, sup.phi) == (2, 8.0)


def test_sinal_menor_tambem_reprova_a_viga():
    """Topo a 25 cm: hs = 25, hi = 10, z = 32,5 cm. No trecho |Md| = q·1,65·3,35/2 = 2,76375·q: +100,88 (q = 36,5) e −100,05
    kN·m (q = 36,2). O negativo, menor, comprime o banzo de baixo: N/A = 10005/32,5/(20·10) = 1,539 kN/cm² = 15,39 MPa,
    já acima de αc·ηc·fcd = 15,18 MPa (sem contar o momento do banzo). O positivo comprime os 25 cm de cima e passa."""
    res, _arm = _caso(36.5, 36.2, replace(FURO, topo=0.25))
    (f,) = res.furos
    assert f.armadura.tracionado_embaixo and f.armadura.sigma_comprimido < f.armadura.sigma_lim
    assert f.oposta.md == pytest.approx(-10005, abs=2) and f.oposta.sigma_comprimido >= 15.39
    assert not f.resiste and not res.ok and not fur.relatorio(f)[0]
    assert any("o banzo comprimido (10,0 cm) passa" in a for a in res.avisos)


def test_conferencia_nas_barras_refaz_os_dois_sinais():
    res, arm = _caso(20.0, 20.0)
    novo = am.conferir_furos(res, arm, am.ParametrosArmacao())
    assert len(novo.furos[0].armaduras) == 2
