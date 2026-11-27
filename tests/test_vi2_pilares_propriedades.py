"""VI.2 — pilares, camada C6 do plano de validação independente: propriedades da envoltória resistente (superfície de
interação N-Mx-My do núcleo de seção), com Hypothesis e semente fixa (perfis do VI.1 em `tests/conftest.py`).

Cada propriedade vale para toda seção retangular armada do domínio sorteado (b e h de 20 a 80 cm, C20 a C90, barras de
10 a 25 mm nos cantos e intermediárias simétricas), não só para os exemplos dos livros:

1. **Limites de N em forma fechada** (camada C2; NBR 6118:2023, 17.2.2 e 8.2.10.1): compressão uniforme εc2 com
   Nmáx = σpico·Ac + As·(σs(εc2) − σpico), σpico = 0,85·ηc·fcd, ηc = (40/fck)^(1/3) acima de 40 MPa,
   εc2 = 2 ‰ + 0,085 ‰·(fck − 50)^0,53 acima de 50 MPa, σs = mín(Es·εc2; fyd) (o concreto é descontado no lugar da
   barra); tração uniforme: Nmín = −As·fyd.
2. **Simetria**: seção e armadura duplamente simétricas dão o mesmo aproveitamento para (Mx, My), (−Mx, My),
   (Mx, −My) e (−Mx, −My).
3. **Homogeneidade radial**: com N constante e a direção fixa, o aproveitamento é linear no módulo do momento
   (definição de projeto, D-224): u(k·M) = k·u(M).
4. **Convexidade** da curva Mx-My em N constante (a superfície de interação do concreto armado com diagramas
   tensão-deformação monótonos é convexa; Fusco, *Solicitações normais*, cap. 4): o ponto médio de dois pontos da
   curva tem aproveitamento ≤ 1.
5. **Interação da 17.2.5 com α = 1 fica dentro**: consequência da convexidade e da simetria; (|Mx|/MRd,xx) +
   (|My|/MRd,yy) = 1 dá aproveitamento ≤ 1 (a expressão é a favor da segurança, por isso a norma a admite).
6. **Monotonicidade na armadura**: aumentar a bitola de todas as barras (mesmas posições) não aumenta o
   aproveitamento sob compressão.
7. **Seção quadrada com armadura invariante por giro de 90°**: u(Mx, My) = u(My, Mx).
"""
from __future__ import annotations

import math

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.concreto.secao.elu import aproveitamento_n_constante, limites_normal, momento_resistente
from estructo.pilares.obliqua import momentos_resistentes_eixos

pytestmark = [pytest.mark.propriedade, pytest.mark.norma("NBR 6118", "17.2.5")]

TOL = 1e-6          # aproveitamento: as buscas do núcleo resolvem a 1e-12 em t e θ; folga para o arredondamento

DIM = st.floats(min_value=0.20, max_value=0.80, allow_nan=False)
FCK = st.sampled_from((20.0, 25.0, 30.0, 35.0, 40.0, 45.0, 50.0, 60.0, 70.0, 80.0, 90.0))
BITOLA = st.sampled_from((10.0, 12.5, 16.0, 20.0, 25.0))
INTERM = st.integers(min_value=0, max_value=3)
FRACAO = st.floats(min_value=0.05, max_value=0.85, allow_nan=False)
ANGULO = st.floats(min_value=0.0, max_value=2.0 * math.pi, allow_nan=False)


def _secao(b, h, fck, phi, nx, ny, c=0.04):
    """Retângulo b × h, barras nos 4 cantos e nx (ny) intermediárias igualmente espaçadas em cada face paralela a x
    (a y), tudo a c do contorno: duplamente simétrica."""
    ax, ay = b / 2 - c, h / 2 - c
    xs = [-ax + 2 * ax * k / (nx + 1) for k in range(nx + 2)]
    ys = [-ay + 2 * ay * k / (ny + 1) for k in range(ny + 2)]
    pos = {(round(x, 12), round(y, 12)) for x in xs for y in (-ay, ay)} | \
          {(round(x, 12), round(y, 12)) for x in (-ax, ax) for y in ys}
    return SecaoConcreto.retangular(Concreto(fck), b, h, [Barra(x, y, phi) for x, y in sorted(pos)])


def _n_de_trabalho(s, frac):
    n_min, n_max = limites_normal(s)
    return n_min + frac * (n_max - n_min)


# ------------------------------------------------------------------------------------------------ 1
@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.norma("NBR 6118", "8.2.10.1")
@given(b=DIM, h=DIM, fck=FCK, phi=BITOLA, nx=INTERM, ny=INTERM)
def test_limites_de_n_em_forma_fechada(b, h, fck, phi, nx, ny):
    s = _secao(b, h, fck, phi, nx, ny)
    fcd = fck * 1000.0 / 1.4
    eta = 1.0 if fck <= 40.0 else (40.0 / fck) ** (1.0 / 3.0)
    sp = 0.85 * eta * fcd
    ec2 = 0.002 if fck <= 50.0 else 0.002 + 0.000085 * (fck - 50.0) ** 0.53
    fyd = 500_000 / 1.15
    ss = min(210_000_000 * ec2, fyd)
    a_s = len(s.barras) * math.pi * (phi / 1000) ** 2 / 4
    n_min, n_max = limites_normal(s)
    assert n_max == pytest.approx(sp * b * h + a_s * (ss - sp), rel=1e-9)
    assert n_min == pytest.approx(-a_s * fyd, rel=1e-9)


# ------------------------------------------------------------------------------------------------ 2 e 3
@given(b=DIM, h=DIM, fck=FCK, phi=BITOLA, nx=INTERM, ny=INTERM, frac=FRACAO, beta=ANGULO,
       k=st.floats(min_value=0.1, max_value=0.95))
def test_simetria_e_homogeneidade(b, h, fck, phi, nx, ny, frac, beta, k):
    s = _secao(b, h, fck, phi, nx, ny)
    n = _n_de_trabalho(s, frac)
    r = momento_resistente(s, n, beta)
    mx, my = k * r.mx, k * r.my
    u = aproveitamento_n_constante(s, n, mx, my)
    assert u == pytest.approx(k, rel=TOL)
    for sx, sy in ((-1, 1), (1, -1), (-1, -1)):
        assert aproveitamento_n_constante(s, n, sx * mx, sy * my) == pytest.approx(u, rel=TOL)


# ------------------------------------------------------------------------------------------------ 4
@given(b=DIM, h=DIM, fck=FCK, phi=BITOLA, nx=INTERM, ny=INTERM, frac=FRACAO, b1=ANGULO, b2=ANGULO)
def test_curva_mx_my_convexa(b, h, fck, phi, nx, ny, frac, b1, b2):
    s = _secao(b, h, fck, phi, nx, ny)
    n = _n_de_trabalho(s, frac)
    r1, r2 = momento_resistente(s, n, b1), momento_resistente(s, n, b2)
    mx, my = 0.5 * (r1.mx + r2.mx), 0.5 * (r1.my + r2.my)
    assume(math.hypot(mx, my) > 1e-6 * max(math.hypot(r1.mx, r1.my), 1.0))
    assert aproveitamento_n_constante(s, n, mx, my) <= 1.0 + TOL


# ------------------------------------------------------------------------------------------------ 5
@given(b=DIM, h=DIM, fck=FCK, phi=BITOLA, nx=INTERM, ny=INTERM, frac=FRACAO,
       t=st.floats(min_value=0.0, max_value=1.0), sx=st.sampled_from((-1, 1)), sy=st.sampled_from((-1, 1)))
def test_interacao_17_2_5_alfa_1_fica_dentro(b, h, fck, phi, nx, ny, frac, t, sx, sy):
    s = _secao(b, h, fck, phi, nx, ny)
    n = _n_de_trabalho(s, frac)
    mrx, mry = momentos_resistentes_eixos(s, n)
    mx, my = sx * t * mrx, sy * (1.0 - t) * mry
    assume(math.hypot(mx, my) > 0.0)
    assert aproveitamento_n_constante(s, n, mx, my) <= 1.0 + TOL


# ------------------------------------------------------------------------------------------------ 6
@given(b=DIM, h=DIM, fck=FCK, nx=INTERM, ny=INTERM, frac=st.floats(min_value=0.5, max_value=0.85),
       beta=ANGULO, i=st.integers(min_value=0, max_value=3))
def test_mais_armadura_nao_aumenta_o_aproveitamento(b, h, fck, nx, ny, frac, beta, i):
    bitolas = (10.0, 12.5, 16.0, 20.0, 25.0)
    fraca, forte = _secao(b, h, fck, bitolas[i], nx, ny), _secao(b, h, fck, bitolas[i + 1], nx, ny)
    n = frac * limites_normal(fraca)[1]                  # compressão que as duas seções suportam
    r = momento_resistente(fraca, n, beta)
    mx, my = 0.9 * r.mx, 0.9 * r.my
    assert aproveitamento_n_constante(forte, n, mx, my) <= aproveitamento_n_constante(fraca, n, mx, my) + TOL


# ------------------------------------------------------------------------------------------------ 7
@given(a=DIM, fck=FCK, phi=BITOLA, n_i=INTERM, frac=FRACAO, beta=ANGULO, k=st.floats(min_value=0.1, max_value=0.95))
def test_quadrada_invariante_por_giro_de_90(a, fck, phi, n_i, frac, beta, k):
    s = _secao(a, a, fck, phi, n_i, n_i)
    n = _n_de_trabalho(s, frac)
    r = momento_resistente(s, n, beta)
    mx, my = k * r.mx, k * r.my
    assert aproveitamento_n_constante(s, n, my, mx) == pytest.approx(aproveitamento_n_constante(s, n, mx, my),
                                                                     rel=TOL)
