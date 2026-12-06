"""L.7c4b (05/12/2026, D-1141): faces do furo fora da dispensa da 13.2.5.2 armadas como borda livre (NBR 6118:2023 20.2
e figura 20.1; Fusco, «Técnica de armar as estruturas de concreto», 2ª ed., figura 8.4-h). Oráculos à mão.

Painel sintético: laje 4,0 × 5,0 m entre eixos, vigas 20 cm (cobrimento 3,0 cm), h = 10 cm, c = 2,5 cm, C30, CA-50;
furo de 60 × 60 cm de (1,70; 2,20) a (2,30; 2,80) (0,60 > lx/10 = 0,40: fora da dispensa).
Positivo em x ø 10 c/12; em y ø 8 c/12.

ℓb (9.4.2.4, C30, boa aderência): fbd = 2,25 · 0,7 · 0,3 · 30^(2/3) / 1,4 = 3,2582 MPa;
ℓb(ø 10) = (10/4) · 434,78 / 3,2582 = 333,6 mm; ℓb(ø 8) = 266,9 mm.

U das faces x = 1,70 e x = 2,30 (barras em x, bitola e s do positivo em x):
- s = mín(0,12; 2h = 0,20; 0,20) = 0,12; perna h − 2c = 5 cm; aba = máx(2h = 20; 33,36) → 34 cm;
- ponta na face menos c: 1,70 − 0,025 = 1,675 (aba de 1,335 a 1,675) e 2,30 + 0,025 = 2,325 (até 2,665);
- ao longo da face de 2,20 + 0,06 = 2,26 a 2,80 − 0,06 = 2,74: n = teto(0,48/0,12) + 1 = 5 por face.
2 barras em cada uma dessas faces (ao longo de y), ø 10, 2h + ℓb = 0,20 + 0,3336 = 0,5336 m além de cada canto:
de 1,6664 a 3,3336 → 166,72 → C = 167.
Faces y = 2,20 e 2,80 (ø 8): aba = máx(20; 26,69) → 27 cm; barras ao longo de x de 1,70 − 0,4669 a 2,30 + 0,4669:
153,38 → C = 154.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import furos as fu
from estructo.lajes import painel as pn

FURO = (1.70, 2.20, 2.30, 2.80)


def _lp(furo=FURO):
    apoios = {lado: pn.Apoio(lado, "v", "V", 0.20, 0.03) for lado in pn.LADOS}
    pa = pn.Painel("L", "L1", 0.0, 0.0, 4.0, 5.0, 0.10, apoios, 2.0, (furo,))
    camadas = [dm.Camada(dm.POSITIVA_2D, "x", dm.INFERIOR, bitola=10.0, espacamento=0.12),
               dm.Camada(dm.POSITIVA_2D, "y", dm.INFERIOR, bitola=8.0, espacamento=0.12)]
    dim = SimpleNamespace(camadas=camadas)
    return SimpleNamespace(painel=pa, dimensionamento=dim, armacao=am.ArmacaoLaje(pa, dim, []))


def _ts(f, d):
    k = 1 if d == "x" else 0
    n = f.quantidade
    return [round(f.inicio[k] + i * (f.fim[k] - f.inicio[k]) / (n - 1), 4) for i in range(n)]


@pytest.mark.norma("NBR 6118", "20.2")
def test_u_e_barras_das_faces_a_mao():
    posicoes, avisos = fu.faces_como_borda(_lp(), FURO, 0.025, 30.0, 500.0, 2.0)
    us = [p for p in posicoes if p.papel == am.PAPEL_U_BORDA_LIVRE]
    barras = [p for p in posicoes if p.papel == am.PAPEL_BORDA_LIVRE]
    assert len(us) == 4 and len(barras) == 4
    ux = sorted((p for p in us if p.direcao == "x"), key=lambda p: p.faixas[0].eixo[0][0])
    assert [p.trechos for p in ux] == [[0, 34, 5], [5, 34, 0]]
    assert [p.retornos for p in ux] == [(0, 34), (34, 0)]
    assert all(p.bitola == 10.0 and p.espacamento == pytest.approx(0.12) and p.face == dm.SUPERIOR for p in ux)
    (f0,), (f1,) = ux[0].faixas, ux[1].faixas
    assert sorted(q[0] for q in f0.eixo) == pytest.approx([1.335, 1.675])
    assert sorted(q[0] for q in f1.eixo) == pytest.approx([2.325, 2.665])
    assert _ts(f0, "x") == pytest.approx([2.26, 2.38, 2.50, 2.62, 2.74])
    uy = [p for p in us if p.direcao == "y"]
    assert all(p.bitola == 8.0 and 27 in p.trechos for p in uy)
    # 2 barras por face, ao longo dela, na linha da ponta do U
    by = [p for p in barras if p.direcao == "y"]                # faces x = 1,70 e 2,30
    assert all(p.bitola == 10.0 and p.trechos == [0, 167, 0] and p.quantidade == 2 for p in by)
    assert sorted(p.faixas[0].eixo[0][0] for p in by) == pytest.approx([1.675, 2.325])
    bx = [p for p in barras if p.direcao == "x"]
    assert all(p.bitola == 8.0 and p.trechos == [0, 154, 0] for p in bx)
    assert len(avisos) == 2 and "5 U ø 10 c/12" in avisos[0]


def test_furo_dispensado_sem_u():
    lp = _lp((1.85, 2.35, 2.15, 2.65))                          # 0,30 ≤ lx/10 = 0,40: dispensa
    res = fu.armar(lp, 0.025, 30.0, 500.0)
    assert res.faces == [] and not any(p.papel == am.PAPEL_U_BORDA_LIVRE for p in lp.armacao.posicoes)


def test_furo_fora_da_dispensa_recebe_u_e_criterio_desliga():
    lp = _lp()
    res = fu.armar(lp, 0.025, 30.0, 500.0)
    assert len(res.faces) == 8
    assert sum(p.quantidade for p in lp.armacao.posicoes if p.papel == am.PAPEL_U_BORDA_LIVRE) == 20
    lp = _lp()
    assert fu.armar(lp, 0.025, 30.0, 500.0, faces_borda=False).faces == []
