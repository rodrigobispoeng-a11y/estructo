"""D-427 (hipótese, 20/11/2026): porta-estribos construtivos no topo da sapata com estribos e sem armadura superior.

Oráculo à mão: estribos fechados de dois ramos ao longo de x (SapataCalc design.malha_transversal), grade de 26 cm;
dois estribos por fila nas filas y = ±0,26 m, com ramos em x = −0,39/−0,13 e 0,13/0,39. Os cantos de cima ficam
nessas quatro abscissas: 4 barras paralelas a y, em −39, −13, 13 e 39 cm, ø 8 (o do estribo, mínimo de 8 mm). O
gancho a 135° do estribo envolve barra longitudinal no canto (NBR 6118:2023, 9.4.6).
Até o cobrimento (Eng. Rodrigo, 21/11/2026, no lugar do «só na região armada» de 20/11), como toda malha superior:
por dentro da dobra da inferior paralela (D-382), recuo de ø_inf + D_inf/2 + ø_sup = 1,0 + 2,5 + 0,8 = 4,3 cm de cada
lado (pino D = 5ø para ø10 CA-50, NBR 6118:2023 Tabela 9.1); reta = 120 − 2·3 − 2·4,3 = 105,4 → 105 cm (ao cm, para baixo).
"""
from __future__ import annotations

import math

from estructo.aplicacoes import sapata as sp
from estructo.aplicacoes import sapata_desenho as sd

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
    assert pe.reta == 105
    assert arm.estribos and arm.estribos[0].nome == "N4"          # numerados depois das barras


def test_sem_porta_estribos_com_superior_de_calculo_ou_no_modo_sapatacalc():
    d = _dados(malhas={"inferior_x": sp.Malha(10.0, 8, 0.15), "inferior_y": sp.Malha(10.0, 8, 0.15),
                       "superior_x": sp.Malha(10.0, 8, 0.15)})
    assert [p.chave for p in sp.detalhar(d).posicoes if p.face == "superior"] == ["superior_x"]
    assert not [p for p in sp.detalhar(_dados(), compativel_sapatacalc=True).posicoes if p.face == "superior"]


def test_sem_estribos_sem_porta_estribos():
    assert sp.porta_estribos(_dados(estribos=None)) is None


def _dist(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    k = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / ((dx * dx + dy * dy) or 1.0)))
    return math.hypot(ax + k * dx - px, ay + k * dy - py)


def test_circulos_dos_cortes_nao_sobrepoem_linhas_de_ferro():
    """Pedido do Eng. Rodrigo (21/11/2026): no corte, o círculo da barra cortada (maior que o ø no papel) não sobrepõe
    a linha da barra da outra direção nem o ramo do estribo. Conferência geométrica: a distância do centro de cada
    círculo a cada segmento de ferro (barras e estribos, no nível N_BARRA) é de pelo menos o raio."""
    doc = sd.documento(sp.detalhar(_dados()))
    circulos = [o.primitiva for o in doc.objetos if o.nivel == sd.N_BARRA_CORTE and o.primitiva is not None
                and o.primitiva.tipo == "Círculo"]
    segs = []
    for o in doc.objetos:
        p = o.primitiva
        if o.nivel != sd.N_BARRA or p is None or p.tipo not in ("Linha", "Polilinha"):
            continue
        pts = list(p.pontos) + ([p.pontos[0]] if getattr(p, "fechada", False) else [])
        segs += list(zip(pts, pts[1:]))
    # na planta, o ponto na ponta do traço do estribo marca o ramo (não é barra cortada)
    pontas = {(round(x, 9), round(y, 9)) for a, b in segs for x, y in (a, b)}
    circulos = [c for c in circulos if (round(c.pontos[0][0], 9), round(c.pontos[0][1], 9)) not in pontas]
    assert circulos and segs
    for c in circulos:
        assert min(_dist(c.pontos[0], a, b) for a, b in segs) >= c.raio - 1e-9
