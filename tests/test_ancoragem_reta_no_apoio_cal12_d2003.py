"""CAL.12 (D-2003, 11/12/2026): no apoio extremo, o trecho RETO das barras de baixo dentro do apoio alcança o ℓb,nec com
gancho; o que faltar vai a grampos horizontais (critério K4 = 1 do TQS, caso 3; 18.3.2.4.1 «a partir da face do
apoio» e 9.4.2.5, α = 0,7). Até a CAL.11 a perna vertical do gancho completava o ℓb,nec.

Caso: viga 20/50 biapoiada em pilares de 15 cm (eixos a 5,0 m), q = 24 kN/m, fck 25, c = 2,5 cm, φt = 5 mm, positivos
2 ø12,5 aos apoios (o caso de `test_vigas_grampo_ancoragem`, com o apoio de 15 cm no lugar de 12 cm).

Oráculo à mão (CA-50, fyd = 434,78 MPa):
- fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa; fbd = 2,25·1,2825 = 2,886 MPa (boa aderência, 9.3.2.1);
- ℓb ø12,5 = (12,5/4)·434,78/2,886 = 470,8 mm = 47,08 cm; ℓb ø10 = 37,66 cm (9.4.2.4);
- t − c = 15 − 2,5 = 12,5 cm ≥ r + 5,5φ = (2,5 + 5,5)·1,25 = 10 cm: o gancho cabe (18.3.2.4.1);
- ℓb,nec = 0,7·47,08·As,rst/As,ef, As,ef = 2·1,2272 = 2,454 cm² (9.4.2.5), no mínimo máx(0,3·47,08; 12,5 cm; 10 cm)
  = 14,1 cm; com As,rst = 1,339 cm² (do dimensionamento): 0,7·47,08·1,339/2,454 = 17,98 cm > 12,5 → grampos;
- parte da força nos grampos = (17,98 − 12,5)/17,98 = 0,305; As = 0,305·1,339 = 0,408 cm²; n = ⌈0,408/(2·0,785)⌉ = 1;
- grampo ø10: perna = ⌈12,5 + 37,66⌉ = 51 cm (D-409), largura = ⌊20 − 5 − 1⌋ = 14 cm, C = 2·51 + 14 = 116 cm;
- as barras ficam com o gancho mínimo a 90° (9.4.2.3): 8φ + 2,5φ + φ = 11,5·1,25 = 14,4 → 15 cm.
"""
import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga


def _caso(t=0.15, **k):
    res = dm.dimensionar_viga(_viga([0.0, 5.0], t=t), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    return am.armar_viga(res, am.ParametrosArmacao(**k))


def test_oraculos_a_mao():
    fctd = 0.7 * 0.3 * 25 ** (2 / 3) / 1.4
    fbd = 2.25 * fctd
    assert fbd == pytest.approx(2.886, abs=1e-3)
    assert 12.5 / 4 * 434.78 / fbd / 10 == pytest.approx(47.08, abs=0.01)
    assert 10.0 / 4 * 434.78 / fbd / 10 == pytest.approx(37.66, abs=0.01)
    assert 0.7 * 47.08 * 1.339 / 2.454 == pytest.approx(17.98, abs=0.01)
    assert math.ceil(0.305 * 1.339 / (2 * 0.785)) == 1
    assert math.ceil(12.5 + 37.66) == 51 and math.ceil(11.5 * 1.25) == 15


def test_trecho_reto_curto_ganha_grampo_e_gancho_minimo():
    arm = _caso(ancoragem_reta_no_apoio=True)
    a = next(x for x in arm.ancoragens if "inferior" in x.rotulo and "P1" in x.rotulo)
    assert a.ok and a.disponivel == pytest.approx(12.5)
    assert a.lb == pytest.approx(47.08, abs=0.01)
    assert a.as_ef == pytest.approx(2.454, abs=1e-3)
    assert a.lb_nec == pytest.approx(0.7 * a.lb * a.as_calc / a.as_ef, abs=1e-6)
    assert a.lb_nec > a.disponivel
    falta = (a.lb_nec - a.disponivel) / a.lb_nec
    n = max(1, math.ceil(a.as_calc * falta / (2 * math.pi * 1.0 ** 2 / 4) - 1e-9))
    g0, g1 = sorted(arm.grampos_ancoragem, key=lambda g: g.s0)
    assert (g0.apoio, g1.apoio, g0.sentido, g1.sentido) == ("P1", "P2", 1, -1)
    assert all((g.qtd, g.phi, g.perna, g.largura, g.comprimento, g.face) == (n, 10.0, 51, 14, 116, am.INFERIOR)
               for g in (g0, g1))
    assert n == 1
    pos = [b for b in arm.barras if b.face == am.INFERIOR and "até os apoios" in b.descricao]
    assert pos and all(b.gancho_e == 15 and b.gancho_d == 15 for b in pos)
    assert any("D-2003" in c[2] for c in arm.comprimentos)
    assert not any("insuficiente" in x for x in arm.avisos)


def test_desligado_a_perna_completa_como_antes():
    arm = _caso(ancoragem_reta_no_apoio=False)
    assert arm.grampos_ancoragem == []


def test_trecho_reto_que_alcanca_nao_muda():
    """Apoio de 40 cm: t − c = 37,5 cm > ℓb,nec (≤ 0,7·47,08 = 33,0 cm com As,rst ≤ As,ef): sem grampos."""
    arm = _caso(t=0.40, ancoragem_reta_no_apoio=True)
    a = next(x for x in arm.ancoragens if "inferior" in x.rotulo)
    assert a.disponivel >= a.lb_nec
    assert arm.grampos_ancoragem == []


def test_gancho_que_nao_cabe_segue_a_d409():
    """Apoio de 12 cm (t − c = 9,5 < 10 cm): continua o caso da D-409 (barras retas, grampo pela força toda)."""
    a409 = _caso(t=0.12)
    a2003 = _caso(t=0.12, ancoragem_reta_no_apoio=True)
    assert [(g.qtd, g.perna) for g in a409.grampos_ancoragem] == [(g.qtd, g.perna) for g in a2003.grampos_ancoragem]


def test_criterio_no_catalogo_e_no_processamento():
    from estructo import criterios as cr
    assert cr.valor_efetivo("vigas_ancoragem_reta_no_apoio", (), "NBR 6118:2023").valor is True
    import inspect
    from estructo.vigas import processamento as vpr
    assert "ancoragem_reta_no_apoio=bool(v(\"vigas_ancoragem_reta_no_apoio\"))" in inspect.getsource(vpr)
