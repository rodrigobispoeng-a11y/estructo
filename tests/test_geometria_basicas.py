"""Revisão do código (24/12/2026): as contas de geometria plana que estavam copiadas em vários módulos. Oráculos: figuras
simples, com o valor à mão."""
import pytest

from estructo.geometria import basicas as gb


def test_distancia_ao_trecho():
    assert gb.distancia_ao_trecho((3, 4), (0, 0), (10, 0)) == 4.0
    assert gb.distancia_ao_trecho((13, 4), (0, 0), (10, 0)) == 5.0          # além da ponta: 3-4-5
    assert gb.distancia_ao_trecho((3, 4), (0, 0), (0, 0)) == 5.0            # trecho de comprimento zero


def test_ponto_no_poligono_em_l():
    ele = [(0, 0), (4, 0), (4, 1), (1, 1), (1, 3), (0, 3)]
    assert gb.ponto_no_poligono((0.5, 2), ele) and gb.ponto_no_poligono((3, 0.5), ele)
    assert not gb.ponto_no_poligono((2, 2), ele) and not gb.ponto_no_poligono((5, 0.5), ele)
    assert gb.ponto_no_poligono((0.5, 2), tuple(ele))


def test_trechos_cruzam_so_no_interior():
    assert gb.trechos_cruzam((0, 0), (2, 2), (0, 2), (2, 0))
    assert not gb.trechos_cruzam((0, 0), (1, 1), (1, 1), (2, 0))            # tocam na ponta
    assert not gb.trechos_cruzam((0, 0), (1, 0), (0, 1), (1, 1))


def test_caixa_abscissa_trecho_e_anel():
    pts = [(0.0, 0.0), (3.0, 0.0), (3.0, 4.0)]
    assert gb.caixa(pts) == (0.0, 0.0, 3.0, 4.0)
    assert gb.ponto_na_abscissa(pts, 5.0) == pytest.approx((3.0, 2.0))
    assert gb.ponto_na_abscissa(pts, -1.0) == (0.0, 0.0) and gb.ponto_na_abscissa(pts, 99.0) == (3.0, 4.0)
    assert gb.trecho_mais_longo(pts) == 1
    assert gb.trecho_mais_longo([(0, 0), (1, 0), (2, 0), (3, 0)]) == 1      # empate: o do meio
    assert gb.anel_aberto([*pts, pts[0]]) == pts and gb.anel_aberto(pts) == pts
