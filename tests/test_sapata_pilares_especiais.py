"""Sapata sob pilares especiais (pedido do Eng. Rodrigo, 20/11/2026): pilar circular com o diâmetro do modelo e
retângulo girado cotado nos lados.

Oráculos à mão: o pilar circular é o polígono regular de mesma área do círculo (D-81); de 0,50 m de diâmetro sai
de novo 0,50 (e não a caixa, 0,501). Retângulo 0,50 × 0,20 girado 30°: lados fora dos eixos, perpendiculares.
"""
from __future__ import annotations

import math

import pytest

from estructo.aplicacoes import sapata_desenho as sd
from estructo.geometria.solidos import circulo_pilar


def test_diametro_do_pilar_circular():
    cx, cy, dm = sd.circulo_de(circulo_pilar(0.3, -0.2, 0.50))
    assert (cx, cy, dm) == (pytest.approx(0.3), pytest.approx(-0.2), pytest.approx(0.50, abs=1e-9))
    xs = [p[0] for p in circulo_pilar(0.0, 0.0, 0.50)]
    assert max(xs) - min(xs) > 0.5005            # a caixa do polígono passa do diâmetro
    assert sd.circulo_de([(0, 0), (0.5, 0), (0.5, 0.2), (0, 0.2)]) is None


def test_retangulo_girado():
    a = math.radians(30)
    c, s = math.cos(a), math.sin(a)
    pts = [(c * u - s * v, s * u + c * v) for u, v in ((-0.25, -0.1), (0.25, -0.1), (0.25, 0.1), (-0.25, 0.1))]
    assert sd.retangulo_girado(pts)
    assert not sd.retangulo_girado([(-0.25, -0.1), (0.25, -0.1), (0.25, 0.1), (-0.25, 0.1)])
    assert not sd.retangulo_girado([(0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6)])


# --- pilares em vista além do plano do corte (pedido do Eng. Rodrigo, 21/11/2026) ----------------------------------
# Oráculos à mão. L de 60 × 60 com abas de 20: aba vertical x 0..20 (y 0..60), aba de baixo y 0..20 (x 0..60).
L60 = [(0.0, 0.0), (0.6, 0.0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0.0, 0.6)]
# U de 80 × 50 aberto para cima: base y 0..20, abas x 0..20 e 60..80 até y = 50.
U80 = [(0.0, 0.0), (0.8, 0.0), (0.8, 0.5), (0.6, 0.5), (0.6, 0.2), (0.2, 0.2), (0.2, 0.5), (0.0, 0.5)]


def test_u_cortado_nas_abas_da_dois_trechos():
    from estructo.aplicacoes import sapata_desenho as sd
    # A-A em y = 0,25 (centro da caixa): corta as duas abas
    assert sd.trechos_corte(U80, "x", 0.25) == [pytest.approx((0.0, 0.2)), pytest.approx((0.6, 0.8))]
    # na base (y = 0,10) um trecho só, a largura toda
    assert sd.trechos_corte(U80, "x", 0.10) == [pytest.approx((0.0, 0.8))]


def test_l_em_vista_no_corte_b():
    """B-B em x = 0,30 (visto da direita: vê o que fica em x < 0,30): corta a aba de baixo (u = y de 0 a 0,20) e vê a
    aba vertical até y = 0,60 — trecho em vista de 0,20 a 0,60, com a aresta em u = 0,60."""
    from estructo.aplicacoes import sapata_desenho as sd
    cortes = sd.trechos_corte(L60, "y", 0.30)
    assert cortes == [pytest.approx((0.0, 0.2))]
    vistos, us = sd.vista_alem(L60, "y", 0.30)
    assert sd._menos(vistos, cortes) == [pytest.approx((0.2, 0.6))]
    assert 0.6 in [pytest.approx(u) for u in us]


def test_l_sem_vista_no_corte_a():
    """A-A em y = 0,30 (visto de baixo: vê o que fica em y > 0,30): corta a aba vertical (x 0..0,20) e além dela só há
    a mesma aba — nada em vista."""
    from estructo.aplicacoes import sapata_desenho as sd
    cortes = sd.trechos_corte(L60, "x", 0.30)
    vistos, _us = sd.vista_alem(L60, "x", 0.30)
    assert sd._menos(vistos, cortes) == []
