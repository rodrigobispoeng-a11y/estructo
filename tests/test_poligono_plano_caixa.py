"""Contorno do plano de corte dentro da caixa (pedido de 10/11/2026). Oráculos à mão."""
import math

import pytest

from estructo.geometria.secao_corte import poligono_do_plano_na_caixa

CAIXA = (0.0, 0.0, 0.0, 2.0, 4.0, 6.0)


def test_plano_horizontal_e_o_retangulo_da_caixa():
    pts = poligono_do_plano_na_caixa((1.0, 1.0, 3.0), (0.0, 0.0, -1.0), CAIXA)
    assert len(pts) == 4 and {(round(x, 9), round(y, 9)) for x, y, _ in pts} == {(0, 0), (2, 0), (0, 4), (2, 4)}
    assert all(z == pytest.approx(3.0) for _, _, z in pts)


def test_plano_inclinado_corta_um_hexagono_no_cubo():
    # cubo 0..1, plano x + y + z = 1,5 pelo centro: hexágono regular de lado √2/2 (área 3√3/4)
    pts = poligono_do_plano_na_caixa((0.5, 0.5, 0.5), (1.0, 1.0, 1.0), (0, 0, 0, 1, 1, 1))
    assert len(pts) == 6 and all(sum(q) == pytest.approx(1.5) for q in pts)
    lados = [math.dist(pts[i], pts[(i + 1) % 6]) for i in range(6)]
    assert lados == pytest.approx([math.sqrt(2) / 2] * 6)


def test_plano_fora_da_caixa_nao_tem_contorno():
    assert poligono_do_plano_na_caixa((0.0, 0.0, 9.0), (0.0, 0.0, 1.0), CAIXA) == []
