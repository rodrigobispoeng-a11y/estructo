"""Seção cortada (I.6c, VIS-06). Oráculos à mão: área da seção = b × h do retângulo cortado, contorno menos furos,
e a seção de um prisma por um plano inclinado de θ com a horizontal tem área A_horizontal / cos θ."""
import math

import numpy as np
import pytest

from estructo.geometria.secao_corte import base_do_plano, secoes_da_malha
from estructo.geometria.solidos import Prisma
from estructo_ui.vista3d.malha import malha_de_prismas


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _secoes(prismas, ponto, normal):
    m = malha_de_prismas(prismas)
    return secoes_da_malha(m.pontos, m.triangulos, m.elemento, ponto, normal)


def test_pilar_girado_cortado_na_horizontal_da_b_vezes_h():
    # pilar 20 × 40 cm girado 30°: a seção horizontal é o próprio retângulo, A = 0,20 · 0,40 = 0,080 m²
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    canto = [(-0.10, -0.20), (0.10, -0.20), (0.10, 0.20), (-0.10, 0.20)]
    contorno = tuple((1.0 + x * c - y * s, 2.0 + x * s + y * c) for x, y in canto)
    p = Prisma("p", "P1", "Pilar", "t", 0, contorno, (), 0.0, 3.0)
    secoes = _secoes([p], (0.0, 0.0, 1.5), (0.0, 0.0, -1.0))
    assert len(secoes) == 1 and secoes[0].prisma == 0
    assert secoes[0].area == pytest.approx(0.080, abs=1e-9)
    assert np.allclose(secoes[0].pontos[:, 2], 1.5)
    assert sum(abs(np.cross(*(secoes[0].pontos[t[1:]] - secoes[0].pontos[t[0]]))[2]) / 2
               for t in secoes[0].triangulos) == pytest.approx(0.080, abs=1e-9)     # a triangulação cobre a área


def test_viga_cortada_na_vertical_da_b_vezes_h_em_elevacao():
    # viga 14 × 50 ao longo de x, cortada em x = 2 m: seção 0,14 · 0,50 = 0,070 m²; u horizontal (largura 0,14),
    # v vertical (altura 0,50)
    v = Prisma("v", "V1", "Viga", "t", 0, _ret(0.0, -0.07, 4.0, 0.07), (), 2.5, 3.0)
    s, = _secoes([v], (2.0, 0.0, 0.0), (1.0, 0.0, 0.0))
    assert s.area == pytest.approx(0.070, abs=1e-9)
    assert np.ptp(s.uv[:, 0]) == pytest.approx(0.14) and np.ptp(s.uv[:, 1]) == pytest.approx(0.50)
    assert np.allclose(s.pontos[:, 0], 2.0)


def test_laje_com_furo_na_horizontal_e_na_vertical():
    # laje 5 × 4 com furo 1 × 1 (x 1–2, y 1–2), 12 cm: horizontal A = 20 − 1 = 19 m², com um furo
    laje = Prisma("l", "L1", "Laje", "t", 0, _ret(0.0, 0.0, 5.0, 4.0), (_ret(1.0, 1.0, 2.0, 2.0),), -0.12, 0.0)
    s, = _secoes([laje], (0.0, 0.0, -0.06), (0.0, 0.0, -1.0))
    assert s.area == pytest.approx(19.0, abs=1e-9) and len(s.furos) == 1
    # vertical em x = 1,5 m atravessa o furo: dois retângulos, y 0–1 e 2–4, A = (1 + 2) · 0,12 = 0,36 m²
    duas = _secoes([laje], (1.5, 0.0, 0.0), (-1.0, 0.0, 0.0))
    assert len(duas) == 2
    assert sum(x.area for x in duas) == pytest.approx(0.36, abs=1e-9)
    assert sorted(round(x.area, 9) for x in duas) == [0.12, 0.24]


def test_plano_inclinado_45_graus_divide_a_area_pelo_cosseno():
    # pilar 20 × 20; plano com normal (1, 0, 1)/√2 (45° com a horizontal): A = 0,04 / cos 45° = 0,04 √2
    p = Prisma("p", "P1", "Pilar", "t", 0, _ret(-0.1, -0.1, 0.1, 0.1), (), 0.0, 3.0)
    s, = _secoes([p], (0.0, 0.0, 1.5), (1.0, 0.0, 1.0))
    assert s.area == pytest.approx(0.04 * math.sqrt(2), abs=1e-9)


def test_plano_na_face_ou_fora_nao_da_secao_e_dois_prismas_ficam_separados():
    laje = Prisma("l", "L1", "Laje", "t", 0, _ret(0.0, 0.0, 5.0, 4.0), (), -0.12, 0.0)
    assert _secoes([laje], (0.0, 0.0, 0.0), (0.0, 0.0, -1.0)) == []     # no topo da laje: nada é cortado
    assert _secoes([laje], (0.0, 0.0, 1.0), (0.0, 0.0, -1.0)) == []
    p1 = Prisma("a", "P1", "Pilar", "t", 0, _ret(0.0, 0.0, 0.2, 0.4), (), 0.0, 3.0)
    p2 = Prisma("b", "P2", "Pilar", "t", 0, _ret(1.0, 0.0, 1.3, 0.3), (), 0.0, 3.0)
    secoes = sorted(_secoes([p1, p2], (0.0, 0.0, 1.0), (0.0, 0.0, 1.0)), key=lambda x: x.prisma)
    assert [x.prisma for x in secoes] == [0, 1]
    assert [x.area for x in secoes] == pytest.approx([0.08, 0.09], abs=1e-9)


def test_base_do_plano():
    u, v, n = base_do_plano((0.0, 0.0, 2.0))
    assert np.allclose(u, (1, 0, 0)) and np.allclose(v, (0, 1, 0)) and np.allclose(np.cross(u, v), n)
    u, v, n = base_do_plano((0.0, -1.0, 0.0))
    assert np.allclose(v, (0, 0, 1)) and abs(u[2]) < 1e-12 and np.allclose(np.cross(u, v), n)
