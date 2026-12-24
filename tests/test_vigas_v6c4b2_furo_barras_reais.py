"""V.6c4b2: a alínea d) de 13.2.5.1 (furo × armadura longitudinal) medida nas barras da armação (D-2700).

Oráculo à mão (biapoiada de 5 m, pilares de 20 cm, h = 50, C25, c = 2,5 cm, φt 5, φ12,5; tubo ø10 no meio do vão):
- espaçamentos (18.3.2.2): horizontal máx(2; 1,25; 1,2·1,9) = 2,28 cm; entre camadas máx(2; 1,25; 0,95) = 2 cm;
- lado de dentro da k-ésima camada: 2,5 + 0,5 + 1,25 + (k − 1)·(1,25 + 2) → 4,25; 7,50; 10,75 cm;
- estimativa do dimensionamento (duas camadas): 7,50 cm;
- 20 × 50, q = 10 kN/m: Md = 31,25 kN·m, As ≈ 1,6 cm² → 2 φ12,5 numa camada. Fundo do tubo a 7,0 cm da face: a
  estimativa dava −0,5 cm (não dispensava), a folga real é 7,0 − 4,25 = 2,75 ≥ c = 2,5: dispensa. A 6,5 cm, 2,25 < c: não
  dispensa, sem cortar;
- 14 × 50, q = 32 kN/m: Md = 100 kN·m; 0,68·14·1,7857·x·(46,375 − 0,4x) = 10000 → 6,80x² − 788,4x + 10000 = 0 →
  x = 14,5 cm, As = 0,68·14·1,7857·14,5/43,48 = 5,67 cm² → 5 φ12,5 (6,14); largura interna 14 − 6 = 8 cm →
  ⌊(8 + 2,28)/(1,25 + 2,28)⌋ = 2 por camada: 2 + 2 + 1 em 3 camadas. Fundo do tubo a 9,0 cm: a estimativa dava +1,5 cm (dispensava), a real é 9,0 − 10,75 = −1,75:
  o furo corta a 3ª camada.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo import avisos as av
from estructo.vigas import armacao as am
from estructo.vigas import central
from estructo.vigas import dimensionamento as dm
from estructo.vigas import furos as fu
from estructo.vigas.entrada import FuroNaViga
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga

PAR = am.ParametrosArmacao()


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def _caso(b: float, q: float, fundo_cm: float):
    tubo = FuroNaViga("F1", 2.5, 0.10, 0.10, (50.0 - 10.0 - fundo_cm) / 100.0, circular=True)
    v = replace(_viga([0.0, 5.0]), b=b, furos=(tubo,))
    res = dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, (_biapoiada(q, 5.0),)), _par())
    arm = am.armar_viga(res, PAR)
    return res, arm, am.conferir_furos(res, arm, PAR)


def _embaixo(arm):
    return sum(b.qtd for b in arm.barras if b.face == am.INFERIOR and b.s0 <= 2.5 <= b.s1)


def test_uma_camada_real_dispensa_o_que_a_estimativa_recusava():
    antes, arm, res = _caso(0.20, 10.0, 7.0)
    [f0], [f] = antes.furos, res.furos
    assert _embaixo(arm) == 2
    assert f0.folga_armadura == pytest.approx(-0.5) and not f0.dispensa and f0.armadura is not None
    assert f.folga_real == pytest.approx(2.75, abs=2e-3) and f.dispensa and f.armadura is None
    assert any("Furo F1" in a for a in antes.avisos) and not any("Furo F1" in a for a in res.avisos)
    # o reforço passa a ser o construtivo (D-416): 2 φ8 em cima e embaixo, sem estribo de banzo (a = 10 < 15 cm)
    [fa] = arm.furos
    assert [(fa.peca(p, "barra").qtd, fa.peca(p, "barra").phi) for p in ("sup", "inf")] == [(2, 8.0), (2, 8.0)]
    assert fa.peca("inf", "estribo") is None


def test_folga_menor_que_o_cobrimento_nao_dispensa_nem_corta():
    _antes, _arm, res = _caso(0.20, 10.0, 6.5)
    [f] = res.furos
    assert f.folga_real == pytest.approx(2.25, abs=2e-3)
    assert not f.dispensa and not f.corta_barra and f.armadura is not None


def test_tres_camadas_reais_cortadas_pelo_furo():
    antes, arm, res = _caso(0.14, 32.0, 9.0)
    [f0], [f] = antes.furos, res.furos
    assert _embaixo(arm) == 5
    assert f0.folga_armadura == pytest.approx(1.5) and f0.dispensa and antes.ok
    assert f.folga_real == pytest.approx(-1.75, abs=2e-3) and f.corta_barra and not f.dispensa
    assert not res.ok and sum("corta a armadura longitudinal" in a for a in res.avisos) == 1
    ok, linhas = fu.relatorio(f)
    assert not ok and any("corta a armadura longitudinal da viga em 1,8 cm" in x for x in linhas)


def test_conferir_de_novo_nao_repete_avisos():
    _antes, arm, res = _caso(0.14, 32.0, 9.0)
    assert am.conferir_furos(res, arm, PAR).avisos == res.avisos


def test_central_vig_11():
    _antes, _arm, res = _caso(0.14, 32.0, 9.0)

    class _Ed:
        pavimentos = []
    lista = central.avisos_de_vigas(None, _Ed(), [central.ResultadoVigaEdificio("p", "V1", res)])
    [a] = [x for x in lista if x.codigo == "VIG-11"]
    assert a.gravidade == av.ERRO and "F1 em 1,8 cm" in a.mensagem
    assert not any(x.codigo == "VIG-06" and "corta a armadura" in x.mensagem for x in lista)


def test_barra_dobrada_que_atravessa_o_furo():
    """Trecho inclinado de (1,00 m; 5 cm) a (1,40 m; 45 cm), 45°, e furo de 1,15 a 1,25 m, de 20 a 30 cm: passa pelo
    centro (1,20; 25), 5 cm para dentro, mais o raio de 0,5 cm. Furo de 1,30 a 1,40 m, de 5 a 15 cm: o canto (130; 15)
    está a |130 − 100 − (15 − 5)|/√2 = 14,142 cm do eixo."""
    pts = [(1.00, 5.0), (1.40, 45.0)]
    assert am._folga_da_dobrada(pts, 115, 125, 20, 30, 0.5) == pytest.approx(-5.5, abs=0.2)
    assert am._folga_da_dobrada(pts, 130, 140, 5, 15, 0.5) == pytest.approx(13.642, abs=0.02)
