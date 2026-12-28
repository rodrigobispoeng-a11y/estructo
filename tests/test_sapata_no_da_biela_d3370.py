"""D-3370 (VI.11g2): nó superior das bielas da sapata quando o momento do pé do pilar traciona um lado dele (e > a/6).
Oráculos por conta à mão: pilar 30 × 30, N = 150 kN, a = 0,30 m, d = 0,565 m."""

import pytest

from estructo.fundacoes.sapatas.sapatacalc import design as dz
from estructo.fundacoes.sapatas.sapatacalc import detalhamento as dt
from estructo.fundacoes.sapatas.sapatacalc import structure as st

A = .30


def _carga(e, N=150., x=0., y=0.):
    q = A/2
    p = dz.Pilar("P1", x, y, A, A, ((x-q, y-q), (x+q, y-q), (x+q, y+q), (x-q, y+q)), "Retangular", A*A)
    return dz.CargaPilar(p, N, -N*e, 0.)                 # ey = −Mx/N


def test_no_terco_central_o_trapezio_da_metade():
    # e = 0,03 ≤ 0,05: p(t) = 500 + 12·150·0,03/0,3³·t = 500 + 2.000·t; em [0; 0,15]: F = 75 + 22,5 = 97,5 e
    # S = 500·0,15²/2 + 2.000·0,15³/3 = 5,625 + 2,25 = 7,875 → t = 0,080769 m
    assert st._no_sob_o_pilar(_carga(.03), 1, 1) == pytest.approx(.0807692, abs=1e-6)
    # em [−0,15; 0]: F = 75 − 22,5 = 52,5 e S = −5,625 + 2,25 = −3,375 → t = −0,064286 m
    assert st._no_sob_o_pilar(_carga(.03), 1, -1) == pytest.approx(-.0642857, abs=1e-6)


def test_fora_do_terco_central_so_a_parte_comprimida():
    # e = 0,08: compressão em 3·(0,15 − 0,08) = 0,21 m, de t = −0,06 a 0,15. No lado aliviado o triângulo de 0,06 m tem
    # o centroide a 1/3 dele a partir do centro: t = −0,02 m
    assert st._no_sob_o_pilar(_carga(.08), 1, -1) == pytest.approx(-.02, abs=1e-9)


def test_metade_sem_compressao_usa_a_resultante():
    # e = 0,12: compressão em 0,09 m, de 0,06 a 0,15; a biela do lado aliviado vai à resultante, em +0,12
    assert st._no_sob_o_pilar(_carga(.12), 1, -1) == pytest.approx(.12, abs=1e-9)
    assert st._no_sob_o_pilar(_carga(.12), 1, 1) == pytest.approx(.12, abs=1e-9)
    # resultante fora do pilar (barras tracionadas no equilíbrio): o nó para na face
    assert st._no_sob_o_pilar(_carga(-.40), 1, 1) == pytest.approx(-.15, abs=1e-9)


@pytest.mark.parametrize("centro", (0., .45))
def test_no_nunca_sai_do_pilar(centro):
    # na metade aliviada a força da pressão linear inteira é N/2 − 1,5·N·e/a: com e = a/3 = 0,10 ela se anula e o nó antigo
    # (momento ÷ força) ia ao infinito
    for k in range(-400, 401):
        for lado in (1, -1):
            xn = st._no_sob_o_pilar(_carga(k/2000, y=centro), 1, lado)
            assert abs(xn-centro) <= A/2+1e-12
    # reação de 51 kN a 0,33 m do centro: T = 51·(0,33 + 0,15)/0,565 = 43,3 kN, no máximo; era de 23.336 kN
    xn = st._no_sob_o_pilar(_carga(.10), 1, -1)
    assert dt.tirante(51., -.33, xn, .565)["T"] <= 43.4
