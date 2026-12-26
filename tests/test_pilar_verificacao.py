"""U.10a — verificação do arranjo longitudinal do pilar (17.3.5.3, 18.4.2, Seção 17), norma aplicada à mão no teste.

Caso base: 20 × 50 cm, C30, 6φ16 CA-50 em x = ±6 cm e y = −21, 0, +21 cm (As = 6·2,0106 = 12,064 cm²), Ac = 1000 cm².
"""
import math

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.pilares.verificacao import menor_dimensao, verificar_arranjo


def secao(barras):
    return SecaoConcreto.retangular(Concreto(30), 0.20, 0.50, barras)


BASE = [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.21, 0.0, 0.21)]


def por_item(vs):
    return {v.item: v for v in vs}


def test_arranjo_que_passa_a_mao():
    v = por_item(verificar_arranjo(secao(BASE), [("C1", 1000.0, 20.0, 5.0)]))
    # As,mín = máx(0,15·1000/434 783 = 3,45 cm²; 0,004·1000 = 4,00 cm²) = 4,00 cm²
    assert v["17.3.5.3.1"].limite == pytest.approx(4.0e-4)
    assert v["17.3.5.3.1"].valor == pytest.approx(6 * math.pi * 0.016 ** 2 / 4)
    assert v["17.3.5.3.2"].limite == pytest.approx(80.0e-4)
    assert v["18.4.2.1 (φ máx)"].limite == pytest.approx(25.0)           # 200/8
    # livre: 120 − 16 = 104 mm (em x) contra máx(20; 16; 1,2·19 = 22,8) = 22,8 mm
    assert v["18.4.2.2 (livre mín)"].valor == pytest.approx(104.0)
    assert v["18.4.2.2 (livre mín)"].limite == pytest.approx(22.8)
    # eixos de vizinhas no perímetro: 120 e 210 mm; limite mín(2·200; 400) = 400 mm
    assert v["18.4.2.2 (eixos máx)"].valor == pytest.approx(210.0)
    assert v["18.4.2.2 (eixos máx)"].limite == pytest.approx(400.0)
    # canto (10; 25) até a barra (6; 21): 56,6 mm ≤ 1,25·√2·(30 + 5 + 8) = 76,0 mm
    assert v["18.4.2.2 (vértices)"].ok
    assert all(x.ok for x in v.values())
    assert menor_dimensao(secao(BASE)) == pytest.approx(0.20)


def test_cada_regra_reprova():
    # As,mín pela força normal: Nd = 2000 → 0,15·2000/434 783 = 6,90 cm² > 4φ10 = 3,14 cm²
    quatro = [Barra(x, y, 10.0) for x in (-0.06, 0.06) for y in (-0.21, 0.21)]
    v = por_item(verificar_arranjo(secao(quatro), [("C1", 2000.0, 0.0, 0.0)]))
    assert v["17.3.5.3.1"].limite == pytest.approx(0.15 * 2000 / (500e3 / 1.15))
    assert not v["17.3.5.3.1"].ok
    assert v["17.3.5.3.2"].ok                              # 3,14 cm² ≪ 80 cm²
    # φ 32 > 200/8 = 25; φ 8 < 10
    v = por_item(verificar_arranjo(secao([Barra(x, y, 32.0) for x in (-0.05, 0.05) for y in (-0.2, 0.2)]),
                                   [("C1", 500.0, 0.0, 0.0)]))
    assert not v["18.4.2.1 (φ máx)"].ok
    v = por_item(verificar_arranjo(secao([Barra(x, y, 8.0) for x in (-0.06, 0.06) for y in (-0.21, 0.21)]),
                                   [("C1", 100.0, 0.0, 0.0)]))
    assert not v["18.4.2.1 (φ mín)"].ok
    # só os cantos num 20 × 50: eixos a 420 mm > 400; emenda por traspasse dobra As
    v = por_item(verificar_arranjo(secao(quatro), [("C1", 100.0, 0.0, 0.0)], emenda_traspasse=True))
    assert v["18.4.2.2 (eixos máx)"].valor == pytest.approx(420.0) and not v["18.4.2.2 (eixos máx)"].ok
    assert v["17.3.5.3.2"].valor == pytest.approx(2 * 4 * math.pi * 0.010 ** 2 / 4)
    # barras encostadas: livre 30 − 16 = 14 mm < 22,8; sem barra num vértice
    v = por_item(verificar_arranjo(secao(BASE + [Barra(0.03, 0.21, 16.0)]), [("C1", 100.0, 0.0, 0.0)]))
    assert v["18.4.2.2 (livre mín)"].valor == pytest.approx(14.0) and not v["18.4.2.2 (livre mín)"].ok
    v = por_item(verificar_arranjo(secao([b for b in BASE if not (b.x > 0 and b.y > 0.1)]),
                                   [("C1", 100.0, 0.0, 0.0)]))
    assert not v["18.4.2.2 (vértices)"].ok
    # ELU: momento acima da capacidade
    v = por_item(verificar_arranjo(secao(BASE), [("C9", 1000.0, 400.0, 0.0)]))
    assert v["17.2 (C9)"].valor > 1.0 and not v["17.2 (C9)"].ok
    # circular: seis barras no mínimo
    circ = SecaoConcreto.circular(Concreto(30), 0.40, [Barra(0.14 * math.cos(a), 0.14 * math.sin(a), 16.0)
                                                       for a in (0.0, 2.1, 4.2)])
    v = por_item(verificar_arranjo(circ, [("C1", 500.0, 0.0, 0.0)], circular=True))
    assert not v["18.4.2.2 (circular)"].ok
    assert menor_dimensao(circ) == pytest.approx(0.40, rel=1e-3)


def test_secao_nao_convexa_ou_vazada_e_barra_interna():
    """U.10b2c: L e vazada passam a ser verificadas (antes recusadas). L de 1,0 × 1,0 com pernas de 0,20: bmín é a
    perna (0,20), não a largura do contorno convexo; vazada 0,6 × 0,6 com furo 0,2 × 0,2: bmín = parede de 0,20."""
    perna = SecaoConcreto(Concreto(30), [[(0, 0), (1.0, 0), (1.0, 0.2), (0.2, 0.2), (0.2, 1.0), (0, 1.0)]], [],
                          [Barra(0.05, 0.05, 20.0), Barra(0.95, 0.05, 20.0), Barra(0.05, 0.95, 20.0)])
    v = por_item(verificar_arranjo(perna, [("C1", 100.0, 0.0, 0.0)], aproveitamento=False))
    assert v["18.4.2.1 (φ máx)"].limite == pytest.approx(25.0)               # 200/8
    assert not v["18.4.2.2 (vértices)"].ok                                    # faltam 3 dos 6 vértices
    vazada = SecaoConcreto(Concreto(30), [[(-0.3, -0.3), (0.3, -0.3), (0.3, 0.3), (-0.3, 0.3)]],
                           [[(-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1)]],
                           [Barra(x, y, 16.0) for x in (-0.25, 0.25) for y in (-0.25, 0.25)])
    v = por_item(verificar_arranjo(vazada, [("C1", 100.0, 0.0, 0.0)], aproveitamento=False))
    assert v["18.4.2.1 (φ máx)"].limite == pytest.approx(25.0)
    assert not v["18.4.2.2 (vértices)"].ok and v["18.4.2.2 (vértices)"].valor == 4   # o furo sem barras
    # barra interna no centro não vira "vizinha" no perímetro: o maior vão continua 210 mm
    v = por_item(verificar_arranjo(secao(BASE + [Barra(0.0, 0.10, 16.0)]), [("C1", 100.0, 0.0, 0.0)]))
    assert v["18.4.2.2 (eixos máx)"].valor == pytest.approx(210.0)
