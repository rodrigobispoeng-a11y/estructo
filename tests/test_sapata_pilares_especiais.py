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
