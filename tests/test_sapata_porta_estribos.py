"""D-427 (hipótese, 20/11/2026): porta-estribos construtivos no topo da sapata com estribos e sem armadura superior.

Oráculo à mão: estribos fechados de dois ramos ao longo de x (SapataCalc design.malha_transversal), grade de 26 cm;
dois estribos por fila nas filas y = ±0,26 m, com ramos em x = −0,39/−0,13 e 0,13/0,39. Os cantos de cima ficam
nessas quatro abscissas: 4 barras paralelas a y, em −39, −13, 13 e 39 cm, ø 8 (o do estribo, mínimo de 8 mm). O
gancho a 135° do estribo envolve barra longitudinal no canto (NBR 6118:2023, 9.4.6).
Só na região armada (Eng. Rodrigo, 20/11/2026): de meia grade antes da primeira fila a meia grade depois da última,
mais o cobrimento que a reta desconta: vão de −0,26 − 0,13 − 0,03 = −0,42 a 0,42 m; reta = 84 − 2·3 = 78 cm.
"""
from __future__ import annotations

from estructo.aplicacoes import sapata as sp

PARES = tuple((x0, y, x1, y) for y in (-0.26, 0.26) for x0, x1 in ((-0.39, -0.13), (0.13, 0.39)))


def _dados(**kw):
    base = dict(nome="S", B=1.20, L=1.20, h=0.40, cobrimento=0.03,
                malhas={"inferior_x": sp.Malha(10.0, 8, 0.15), "inferior_y": sp.Malha(10.0, 8, 0.15)},
                estribos=sp.Estribos(8.0, 0.26, PARES))
    base.update(kw)
    return sp.SapataDados(**base)


def test_porta_estribos_nos_cantos_de_cima():
    arm = sp.detalhar(_dados())
    (pe,) = [p for p in arm.posicoes if p.face == "superior"]
    assert (pe.direcao, pe.phi, pe.quantidade) == ("y", 8.0, 4)
    assert [round(c) for c in pe.coordenadas] == [-39, -13, 13, 39]
    assert "D-427" in pe.origem
    assert pe.reta == 78
    assert arm.estribos and arm.estribos[0].nome == "N4"          # numerados depois das barras


def test_sem_porta_estribos_com_superior_de_calculo_ou_no_modo_sapatacalc():
    d = _dados(malhas={"inferior_x": sp.Malha(10.0, 8, 0.15), "inferior_y": sp.Malha(10.0, 8, 0.15),
                       "superior_x": sp.Malha(10.0, 8, 0.15)})
    assert [p.chave for p in sp.detalhar(d).posicoes if p.face == "superior"] == ["superior_x"]
    assert not [p for p in sp.detalhar(_dados(), compativel_sapatacalc=True).posicoes if p.face == "superior"]


def test_sem_estribos_sem_porta_estribos():
    assert sp.porta_estribos(_dados(estribos=None)) is None
