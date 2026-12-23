"""PL.12 (23/12/2026): λ dos relatórios nos pilares sem eixo de simetria paralelo aos lados, pelos eixos principais."""
from __future__ import annotations

import math
from types import SimpleNamespace as NS

import pytest

from estructo.concreto.secao import Concreto, SecaoConcreto
from estructo.pilares.calculadora import esbeltez_do_lance


def _lance(contorno, le_x, le_y):
    return NS(secao=SecaoConcreto(Concreto(30.0), [contorno]), le_x=le_x, le_y=le_y)


def test_l_de_abas_iguais_como_o_tqs():
    """L 40 × 40 × 15 (P1 da obra-padrão), ℓe = 3,00 m. À mão, em cm: A = 975; centroide = (600·20 + 375·7,5)/975 =
    15,192; Ix = Iy = 40·15³/12 + 600·(7,5 − 15,192)² + 15·25³/12 + 375·(27,5 − 15,192)² = 123 093; Ixy =
    600·(20 − 15,192)·(7,5 − 15,192) + 375·(7,5 − 15,192)·(27,5 − 15,192) = −57 692. I1 = 65 401 e I2 = 180 785;
    i = 8,190 e 13,617; λ = 36,63 e 22,03. O TQS dá 36,6 e 22,0 no PILAR.REP."""
    ele = [(0, 0), (.40, 0), (.40, .15), (.15, .15), (.15, .40), (0, .40)]
    lx, ly = esbeltez_do_lance(_lance(ele, 3.0, 3.0))
    assert lx == pytest.approx(36.63, abs=0.02) and ly == pytest.approx(22.03, abs=0.02)
    # com ℓe diferentes, o maior nos dois eixos (a favor da segurança)
    assert esbeltez_do_lance(_lance(ele, 2.0, 3.0))[0] == pytest.approx(36.63, abs=0.02)


def test_retangulo_continua_direcao_a_direcao():
    """25 × 40, ℓe,x = 3,00 e ℓe,y = 2,50: λx = 3·√12/0,40 = 25,98 e λy = 2,5·√12/0,25 = 34,64."""
    ret = [(0, 0), (.25, 0), (.25, .40), (0, .40)]
    lx, ly = esbeltez_do_lance(_lance(ret, 3.0, 2.5))
    assert lx == pytest.approx(3 * math.sqrt(12) / .40) and ly == pytest.approx(2.5 * math.sqrt(12) / .25)
