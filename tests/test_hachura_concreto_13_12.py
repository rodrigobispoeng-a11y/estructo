"""Pedido do Eng. Rodrigo de 13/12/2026, 00h34 (Cuiabá): a hachura de concreto das sapatas e blocos com pena de
0,15 mm e mais variação, misturando agregado graúdo e miúdo.

Oráculo: num quadrado de 1 m com passo 0,03 m (1 111 células), as frações sorteadas (12 % graúdo, 20 % médio, 18 %
miúdo, 38 % areia) dão perto de 133 pedras graúdas de 4 ou 5 lados, ~420 triângulos e ~420 grupos de grãos; os
tamanhos ficam nas faixas pedidas; tudo dentro do polígono e determinístico. A pena no esquema: Bloco.concreto no
estado «formas» no nível 13, que imprime 0,15 mm."""
from __future__ import annotations

import math

import pytest

from estructo.desenho import hachura_concreto as hc
from estructo.geometria import poligonos as pg


def test_agregado_graudo_e_miudo_misturados():
    quadrado = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    pedras, graos = hc.marcas_variadas(quadrado, 0.03, 0.01, 0.0012)
    assert (pedras, graos) == hc.marcas_variadas(quadrado, 0.03, 0.01, 0.0012)
    graudas = [p for p in pedras if len(p) >= 4]
    triangulos = [p for p in pedras if len(p) == 3]
    assert 100 <= len(graudas) <= 170 and 300 <= len(triangulos) <= 550
    lados = [math.dist(t[0], t[1]) for t in triangulos]
    assert min(lados) >= 0.004 - 1e-9 and max(lados) <= 0.011 + 1e-9      # miúdo 0,4–0,6 e médio 0,8–1,1 × 10 mm
    assert any(x < 0.006 for x in lados) and any(x > 0.008 for x in lados)
    diametros = [max(math.dist(a, b) for a in p for b in p) for p in graudas]
    assert max(diametros) <= 0.024 + 1e-9 and max(diametros) > 0.012
    raios = [r for _c, r in graos]
    assert min(raios) >= 0.6 * 0.0012 - 1e-12 and max(raios) <= 1.5 * 0.0012 + 1e-12
    assert all(pg.ponto_no_poligono(q, quadrado) == pg.DENTRO for p in pedras for q in p)


def test_pena_da_hachura_de_concreto():
    from estructo.desenho import config_dwg as cd
    from estructo.desenho import esquema_plotagem as ep
    e = ep.padrao()
    assert e.pena_impressa(e.propriedades("Bloco", "concreto", "formas").nivel).espessura_mm == pytest.approx(0.15)
    assert cd.padrao().partes["Bloco"]["concreto"].espessura_mm == pytest.approx(0.15)
