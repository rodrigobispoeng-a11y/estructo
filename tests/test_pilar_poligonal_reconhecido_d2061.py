"""D-2061 (11/12/2026, P13 da OBRA-7): pilar «Poligonal» do TQS reconhecido como retângulo, L, U ou T e dimensionado
como essa forma.

Oráculo independente: os polígonos são montados à mão com dimensões conhecidas (os vértices escritos aqui, não pelo
código da calculadora), girados de um ângulo dado; o reconhecimento tem de devolver essas dimensões e esse ângulo.
O dimensionamento do «Poligonal» é conferido contra o do mesmo pilar lançado «Em U» (já validado na fatia 4 de
pilares): a seção, os esforços e o caminho são os mesmos, então o arranjo e o estribo têm de ser iguais.
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Pavimento
from estructo.modelo import elementos as el
from estructo.pilares.contrato import EsforcoPilar
from estructo.pilares.poligono_equivalente import equivalente, forma_do_pilar, reconhecer
from tests.test_portico_espacial import _pilar, _pilar_poligonal, _projeto


def _girar(pts, graus, dx=0.0, dy=0.0):
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    return [(c * x - s * y + dx, s * x + c * y + dy) for x, y in pts]


# U aberta para cima: alma 1,20 × 0,20 embaixo, aba da esquerda 0,25 × 0,80, aba da direita 0,15 × 0,60
U_MAO = [(0, 0), (1.20, 0), (1.20, 0.60), (1.05, 0.60), (1.05, 0.20), (0.25, 0.20), (0.25, 0.80), (0, 0.80)]


def test_u_girada_e_reconhecida_com_as_dimensoes_de_mao():
    r = reconhecer(_girar(U_MAO, 30.0, 5.0, -2.0))
    assert r is not None and r.forma == "U"
    assert (r.b, r.h, r.esp_x, r.esp_y, r.esp_x2, r.h2) == pytest.approx((1.20, 0.80, 0.25, 0.20, 0.15, 0.60))
    assert r.angulo == pytest.approx(30.0)


def test_u_espelhada_vira_a_aba_maior_a_direita():
    # a mesma U espelhada em x: aba de 0,80 à direita; o reconhecimento acha a U de abas trocadas (h = aba da esquerda)
    espelhada = [(-x, y) for x, y in reversed(U_MAO)]
    r = reconhecer(espelhada)
    assert r is not None and r.forma == "U"
    assert (r.b, r.h, r.esp_x, r.esp_y, r.esp_x2, r.h2) == pytest.approx((1.20, 0.60, 0.15, 0.20, 0.25, 0.80))


def test_l_t_e_retangulo():
    l_mao = [(0, 0), (0.60, 0), (0.60, 0.15), (0.20, 0.15), (0.20, 0.90), (0, 0.90)]
    r = reconhecer(_girar(l_mao, -12.0))
    assert r.forma == "L" and (r.b, r.h, r.esp_x, r.esp_y) == pytest.approx((0.60, 0.90, 0.20, 0.15))
    assert r.angulo == pytest.approx(348.0)
    t_mao = [(0.30, 0), (0.50, 0), (0.50, 0.55), (0.80, 0.55), (0.80, 0.70), (0, 0.70), (0, 0.55), (0.30, 0.55)]
    r = reconhecer(t_mao)
    assert r.forma == "T" and (r.b, r.h, r.esp_x, r.esp_y) == pytest.approx((0.80, 0.70, 0.20, 0.15))
    # retângulo com um vértice repetido no meio de uma aresta (o LDF do TQS pode trazer)
    r = reconhecer(_girar([(0, 0), (0.20, 0), (0.40, 0), (0.40, 0.25), (0, 0.25)], 90.0))
    assert r.forma == "retangular" and {round(r.b, 6), round(r.h, 6)} == {0.40, 0.25}


def test_poligono_que_nao_e_forma_conhecida_fica_de_fora():
    assert reconhecer([(0, 0), (1, 0), (0.5, 0.8)]) is None                             # triângulo
    assert reconhecer([(0, 0), (1, 0), (1.2, 0.5), (0.2, 0.5)]) is None                 # paralelogramo
    # Z (8 vértices ortogonais, nem U nem T)
    assert reconhecer([(0, 0), (0.6, 0), (0.6, 0.6), (1.0, 0.6), (1.0, 0.8), (0.4, 0.8), (0.4, 0.2), (0, 0.2)]) is None


def _modelo():
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    pu = _pilar(ed, "P1", 0.0, 0.0, 0.2, 0.2, fund, fund, forma="Em U")
    for lc in pu.lances:
        el.definir_abas(pu, lc, [(1.20, 0.20), (0.80, 0.25), (0.60, 0.15)])
    pu.angulo = math.radians(30.0)
    from estructo.geometria.solidos import contorno_do_pilar
    poli = [(x - pu.x, y - pu.y) for x, y in contorno_do_pilar(pu, pu.lances[0])]
    pp = _pilar_poligonal(ed, "P2", 10.0, 0.0, poli, fund, fund)
    for p in (pu, pp):
        p.cobrimento, p.fck = 0.025, 30.0
    return ed, cob, pu, pp


def test_poligonal_dimensiona_igual_a_u_lancada():
    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo
    ed, cob, pu, pp = _modelo()
    assert forma_do_pilar(pp) == "Em U"
    gp, gl = equivalente(pp, pp.lances[0])
    assert gp.forma == "Em U" and pp.forma == "Poligonal" and pp.lances[0].poligono      # o pilar não muda
    res = []
    for p in (pu, pp):
        es = [EsforcoPilar(p.id, cob.id, est, cota, "C1", "ELU", "Estructo", N=2500.0, Mx=mx, My=my, Vx=40.0)
              for est, cota, mx, my in (("base", 0.0, 60.0, -90.0), ("topo", 3.0, -40.0, 70.0))]
        res.append(dimensionar_lance_do_modelo(ed, p, cob.id, es))
    a, b = res
    assert a.escolha.arranjo == b.escolha.arranjo
    assert (a.transversal.phi_t, a.transversal.s) == (b.transversal.phi_t, b.transversal.s)
    assert a.taxa == pytest.approx(b.taxa)
