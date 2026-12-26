"""Modos de câmera para andar no edifício (28/11/2026). Oráculos à mão:
- olho na origem olhando +X (alvo (5, 0, 0)): guinada de 90° → olha +Y, alvo (0, 5, 0); arfagem de 45° → direção
  (cos 45°, 0, sen 45°) = (0,7071; 0; 0,7071); arfagem de 120° para no limite de 85°;
- caminhada de 2 m olhando (1, 1, 1)/√3: a frente horizontal é (1, 1, 0)/√2 → anda (√2, √2, 0) = (1,4142; 1,4142; 0);
  1 m para a direita olhando +X é (0, −1, 0); no voo, 3 m olhando quase para baixo, o olho desce 3 m;
- pisos (topos de laje) em 0, 3 e 6 m: olho em 7,2 m → pés em 5,6 m (+0,05 de folga = 5,65 < 6) → piso 3;
  olho em 7,7 m → pés 6,1 → piso 6, olho vai a 7,6 m.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.geometria.navegacao import (ALTURA_OLHOS, ARFAGEM_MAXIMA, andar, angulos, na_altura_dos_olhos,
                                          olhar_em_volta, piso_abaixo, velocidade_do_arrasto)


def test_olhar_em_volta_gira_no_lugar():
    p, t = olhar_em_volta((0, 0, 0), (5, 0, 0), 90, 0)
    assert p.tolist() == [0, 0, 0] and t.tolist() == pytest.approx([0, 5, 0], abs=1e-12)
    _p, t = olhar_em_volta((0, 0, 0), (5, 0, 0), 0, 45)
    assert (t / 5).tolist() == pytest.approx([math.sqrt(2) / 2, 0, math.sqrt(2) / 2])
    _p, t = olhar_em_volta((0, 0, 0), (5, 0, 0), 0, 120)
    assert angulos((0, 0, 0), t)[1] == pytest.approx(ARFAGEM_MAXIMA)
    assert np.linalg.norm(t) == pytest.approx(5.0)


def test_caminhar_no_plano_e_voar_na_direcao():
    p, t = andar((0, 0, 0), (1, 1, 1), 2.0)
    assert p.tolist() == pytest.approx([math.sqrt(2), math.sqrt(2), 0]) and (t - p).tolist() == pytest.approx([1, 1, 1])
    p, _t = andar((0, 0, 0), (5, 0, 0), 0.0, lado=1.0)
    assert p.tolist() == pytest.approx([0, -1, 0])
    p, _t = andar((0, 0, 10), (0, 0.0001, 0), 3.0, horizontal=False)
    assert p[2] == pytest.approx(7.0, abs=1e-6)
    p, _t = andar((0, 0, 0), (5, 0, 0), 0.0, subir=0.5)
    assert p.tolist() == [0, 0, 0.5]


def test_altura_dos_olhos_sobre_o_piso_de_baixo():
    topos = [0.0, 3.0, 6.0]
    assert piso_abaixo(7.2, topos) == 3.0 and piso_abaixo(7.7, topos) == 6.0 and piso_abaixo(1.0, topos) is None
    p, t = na_altura_dos_olhos((2, 3, 7.7), (2, 8, 5.0), topos)
    assert p.tolist() == pytest.approx([2, 3, 6.0 + ALTURA_OLHOS]) and t[2] == pytest.approx(p[2])
    assert angulos(p, t)[0] == pytest.approx(90.0)                      # a direção em planta fica
    p, _t = na_altura_dos_olhos((0, 0, 0.5), (1, 0, 0.5), topos)        # sem piso abaixo: só nivela
    assert p[2] == 0.5


def test_velocidade_do_percurso():
    assert velocidade_do_arrasto(5, 400, 4.0) == 0.0                    # 5/200 = 2,5 % < 3 %: zona morta
    assert velocidade_do_arrasto(100, 400, 4.0) == pytest.approx(2.0)   # metade da meia tela
    assert velocidade_do_arrasto(-900, 400, 4.0) == -4.0                # limitada


def test_giro_continuo_em_torno_do_eixo_do_edificio():
    from estructo.geometria.navegacao import girar_em_torno
    # centro (10, 0): olho em (20, 0, 5) girado 90° vai a (10, 10, 5); o alvo no eixo (10, 0, 2) fica onde está
    p, t = girar_em_torno((20, 0, 5), (10, 0, 2), (10, 0), 90)
    assert p.tolist() == pytest.approx([10, 10, 5]) and t.tolist() == pytest.approx([10, 0, 2])
    # quatro quartos de volta voltam ao começo; a distância ao eixo não muda
    q = ((20.0, 3.0, 5.0), (12.0, 1.0, 2.0))
    for _ in range(4):
        q = girar_em_torno(*q, (10, 0), 90)
    assert q[0].tolist() == pytest.approx([20, 3, 5]) and q[1].tolist() == pytest.approx([12, 1, 2])
