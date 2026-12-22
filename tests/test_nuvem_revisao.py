"""Nuvem de revisão no formato do BricsCAD (REVCLOUD caligrafia), pedido do Eng. Rodrigo de 20/12/2026.

Oráculo: cálculo manual. Bulge b = 0,5 → ângulo θ = 4·atan(0,5) = 106,26°; sobre a corda c = 8 mm o raio é
r = 8 / (2·sen 53,13°) = 8 / 1,6 = 5,0 mm e a flecha s = b·c/2 = 2,0 mm. Larguras 0,06·8 = 0,48 mm no começo e
0,01·8 = 0,08 mm no fim de cada arco.
"""
import math

import ezdxf
import pytest

from estructo.desenho import nuvem_revisao as nr
from estructo.desenho import saida_folha as sf


def test_cordas_no_sentido_horario_a_partir_do_canto_de_baixo():
    # 32 × 16 mm com corda 8: 2 + 4 + 2 + 4 = 12 arcos; começa subindo o lado esquerdo
    c = nr.cordas((0, 0), (32, 16), 8.0)
    assert len(c) == 12
    assert c[0] == ((0.0, 0.0), (0.0, 8.0)) and c[2] == ((0.0, 16.0), (8.0, 16.0))
    assert c[-1] == ((8.0, 0.0), (0.0, 0.0))
    assert nr.cordas((0, 0), (32, 0), 8.0) == []


def test_pontos_dxf_bulge_e_larguras():
    pts = nr.pontos_dxf((0, 0), (32, 16), 8.0)
    assert len(pts) == 12
    for x, y, w0, w1, b in pts:
        assert (w0, w1, b) == pytest.approx((0.48, 0.08, 0.5))
    assert pts[0][:2] == (0.0, 0.0)


def test_arco_para_dentro_com_flecha_de_2_mm():
    # lado esquerdo, primeira corda (0,0)→(0,8): o fundo do arco em (2, 4), dentro do retângulo
    linha = nr.linha_media((0, 0), (32, 16), 8.0, pontos_por_arco=12)
    assert min(math.dist((2.0, 4.0), p) for p in linha) < 1e-9
    assert all(-1e-9 <= x <= 32 + 1e-9 and -1e-9 <= y <= 16 + 1e-9 for x, y in linha)
    # o raio: o centro do primeiro arco fica em (2 − 5, 4) = (−3, 4); todos os pontos dele a 5 mm do centro
    assert all(math.dist((-3.0, 4.0), p) == pytest.approx(5.0) for p in linha[:13])


def test_caligrafia_grossa_no_comeco_e_fina_no_fim():
    (primeiro, *_) = nr.contornos_caligrafia((0, 0), (32, 16), 8.0, pontos_por_arco=12)
    n = 13                                   # 13 pontos por fora e 13 por dentro
    fora, dentro = primeiro[:n], primeiro[n:][::-1]
    assert math.dist(fora[0], dentro[0]) == pytest.approx(0.48)
    assert math.dist(fora[-1], dentro[-1]) == pytest.approx(0.08)
    assert math.dist(fora[6], dentro[6]) == pytest.approx(0.28)   # no meio, a média


def test_lwpolyline_da_folha_com_larguras():
    dxf = ezdxf.new()
    msp = dxf.modelspace()
    msp.add_lwpolyline(sf.pontos_da_nuvem((10.0, 10.0, 42.0, 26.0)), format="xyseb", close=True)
    (pl,) = msp.query("LWPOLYLINE")
    pts = list(pl.get_points("xyseb"))
    assert len(pts) == 12 and pts[0][:2] == (10.0, 10.0)
    assert all(b == pytest.approx(0.5) and s > e > 0 for *_, s, e, b in pts)
