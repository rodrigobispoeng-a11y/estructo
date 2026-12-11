"""D-1553: inércia à torção laminar do pilar-parede, do U e do L, como o pórtico espacial do TQS.

Oráculos:
- à mão: parede de duas faixas de 3,00 × 0,20 com o lance de 3,00 m (uma divisão, nd = ⌈3,00/3,00⌉ = 1, sem barras
  horizontais intermediárias). Cada faixa é uma coluna bi-engastada que o giro θ do topo desloca de r·θ fora do plano
  (r = 1,50): cortante 12·E·I·r·θ/L³ (Timoshenko & Gere, *Mecânica dos Sólidos*, viga bi-engastada com recalque de
  apoio), I = w·t³/12; o par das duas faixas dá o torsor 24·E·I·r²·θ/L³, mais 2·G·J_faixa·θ/L da torção própria.
  J = Mz·L/(3·G) (D-1553);
- caso executado no TQS V26.8.42 (rodadas EST-NUCLEO-2 e 3, 10/12/2026, divisor 1; J do .POR com 4 algarismos) e o
  núcleo em L da OBRA-4 (divisor 2): tolerância de 0,1 %, o arredondamento do .POR.
"""
import math

import pytest

from estructo.pilares import torcao_laminar as tl
from estructo.pilares.laminas import laminas_da_secao


def _parede(b, t, n):
    w = b / n
    return [tl.Faixa(-b / 2 + w * (k + 0.5), 0.0, 1.0, 0.0, w, t) for k in range(n)]


def test_duas_faixas_bi_engastadas_a_mao():
    e, g, w, t, L, r = 1.0, 1.0 / 2.4, 3.0, 0.20, 3.0, 1.5
    i = w * t ** 3 / 12
    esperado = (24 * e * i * r ** 2 / L ** 2 + 2 * g * tl.J_FAIXA) / (3 * g)
    assert tl.divisoes(L, w) == 1
    # as barras rígidas (E × 10, 2 × 2 m) não são infinitas: 0,1 %
    assert tl.j_laminar(_parede(6.0, t, 2), L, 1.0) == pytest.approx(esperado, rel=1e-3)


def test_uma_faixa_sem_rigidez_e_divisor():
    assert tl.j_laminar(_parede(1.5, 0.25, 1), 3.0, 1.0) == 0.0
    j1 = tl.j_laminar(_parede(1.5, 0.25, 2), 3.06, 1.0)
    assert tl.j_laminar(_parede(1.5, 0.25, 2), 3.06, 2.0) == pytest.approx(j1 / 2, rel=1e-12)


@pytest.mark.parametrize("b, t, n, L, j_tqs", [
    (1.5, 0.25, 2, 2.50, 0.5447e-3), (1.5, 0.25, 2, 3.06, 0.4068e-3), (1.5, 0.25, 2, 4.00, 0.2865e-3),
    (1.5, 0.25, 2, 6.00, 0.1899e-3), (3.0, 0.20, 3, 2.50, 0.2251e-2), (3.0, 0.20, 3, 6.00, 0.5508e-3),
    (1.5, 0.25, 3, 3.00, 0.5424e-3), (3.0, 0.20, 2, 3.00, 0.1303e-2), (3.0, 0.20, 4, 3.00, 0.1769e-2),
    (3.0, 0.20, 6, 6.00, 0.8208e-3), (1.0, 1.00, 2, 3.00, 0.5636e-2),
])
def test_paredes_como_o_tqs(b, t, n, L, j_tqs):
    assert tl.j_laminar(_parede(b, t, n), L, 1.0) == pytest.approx(j_tqs, rel=1e-3)


@pytest.mark.parametrize("L, j_u, j_l", [(2.50, 0.2836, 0.08642), (3.06, 0.2621, 0.08128), (4.00, 0.2286, 0.07026),
                                         (6.00, 0.1809, 0.05528)])
def test_u_e_l_pelas_laminas_do_estructo(L, j_u, j_l):
    """U 250×200 (paredes 20) e L 250×250 (paredes 19): as lâminas do Estructo (alma inteira, abas a partir da face
    interna) divididas em faixas de até 100 cm dão as mesmas faixas que o LDF do TQS (7 e 6)."""
    u = tl.faixas_das_laminas(laminas_da_secao("Em U", 2.5, 2.0, [(2.5, 0.2), (2.0, 0.2), (2.0, 0.2)]))
    l_ = tl.faixas_das_laminas(laminas_da_secao("Em L", 2.5, 2.5, [(2.5, 0.19), (2.5, 0.19)]))
    assert (len(u), len(l_)) == (7, 6)
    assert tl.j_laminar(u, L, 1.0) == pytest.approx(j_u, rel=1e-3)
    assert tl.j_laminar(l_, L, 1.0) == pytest.approx(j_l, rel=1e-3)


def test_faixas_limitadas_pelas_larguras():
    """L117 = 5: a parede 150×25 com faixa máxima de 300 cm sai com ⌈150/125⌉ = 2 faixas, a 300×20 com 3."""
    from estructo.pilares.laminas import LaminaPilar
    assert len(tl.faixas_das_laminas([LaminaPilar("L1", -0.75, 0, 0.75, 0, 0.25)], 3.0, 5.0)) == 2
    assert len(tl.faixas_das_laminas([LaminaPilar("L1", -1.5, 0, 1.5, 0, 0.20)], 3.0, 5.0)) == 3


def _nucleo_obra4():
    def r(x0, y0, x1, y1):
        return [(x0 / 100, y0 / 100), (x1 / 100, y0 / 100), (x1 / 100, y1 / 100), (x0 / 100, y1 / 100)]
    return [tl.faixa_do_retangulo(r(2255.777778, 5066.274785, 2278.777778, 5143.941452)),
            tl.faixa_do_retangulo(r(2255.777778, 4988.608118, 2278.777778, 5066.274785)),
            tl.faixa_do_retangulo(r(2255.777778, 4910.941452, 2278.777778, 4988.608118)),
            tl.faixa_do_retangulo(r(2278.777778, 5124.941452, 2335.777778, 5143.941452))]


@pytest.mark.parametrize("L, j_tqs", [(3.06, 0.3818e-2), (3.42, 0.3273e-2), (3.11, 0.3738e-2), (1.80, 0.7823e-2)])
def test_nucleo_em_l_da_obra4(L, j_tqs):
    """Faixas das «LAMINAS» do LDF (4 faixas, divisor 2). Em 3,42 m a razão 3,42/0,57 dá 7 divisões no TQS (precisão
    simples); com 6 o J sairia 0,5 % maior."""
    assert tl.divisoes(3.42, 0.57) == 7
    assert tl.j_laminar(_nucleo_obra4(), L, 2.0) == pytest.approx(j_tqs, rel=1e-3)
