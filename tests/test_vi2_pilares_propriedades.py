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
4. **Todo ponto de ruína é contorno**: cada ponto da curva Mx-My em N (`curva_mx_my`, achado pela direção θ da
   linha neutra) tem aproveitamento 1 pela busca na direção do momento (`aproveitamento_n_constante`). Vale com a
   curva côncava em trechos, desde que ela seja estrelada em torno de M = 0.
   Até 28/11/2026 esta propriedade era a convexidade da curva (o ponto médio de dois pontos com aproveitamento ≤ 1).
   A curva NÃO é convexa em toda parte (D-696): a ruína do ELU da 17.2.2 é por limite de deformação, não um limite
   plástico. Perto da tração pura (pivô A), a barra mais alongada que fixa os −10 ‰ troca quando a linha neutra
   gira, e a curva faz quina para dentro (até 1,6 % achado, C20). Em C55 a C90, εcu quase igual a εc2 e n < 2 dão
   trechos côncavos de 0,002 % a 0,3 % no domínio 4. O U.12a (12/11/2026) já tinha visto isso no plano N-M. Os
   casos ficam em `test_curva_mx_my_nao_convexa_no_modelo_da_norma`, reproduzidos por um cálculo independente
   (quadratura adaptativa no próprio teste, sem o motor).
5. **Eixos da 17.2.5**: (±MRd,xx, 0) e (0, ±MRd,yy) têm aproveitamento 1. A antiga propriedade «a reta da 17.2.5
   com α = 1 fica dentro» dependia da convexidade e também não vale sempre: um caso C70 sai 0,06 % (o cálculo
   independente confirma, `test_reta_17_2_5_pode_sair_da_superficie`). O motor dimensiona pela superfície exata; a
   17.2.5 só aparece como comparação (`pilares.obliqua.interacao_17_2_5`), então nenhum resultado de projeto muda.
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
from estructo.concreto.secao.elu import aproveitamento_n_constante, curva_mx_my, limites_normal, momento_resistente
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
@given(b=DIM, h=DIM, fck=FCK, phi=BITOLA, nx=INTERM, ny=INTERM, frac=FRACAO,
       n_theta=st.integers(min_value=3, max_value=13), k=st.integers(min_value=0, max_value=12))
def test_pontos_de_ruina_estao_no_contorno(b, h, fck, phi, nx, ny, frac, n_theta, k):
    s = _secao(b, h, fck, phi, nx, ny)
    n = _n_de_trabalho(s, frac)
    pontos = curva_mx_my(s, n, n_theta=n_theta)
    assume(pontos)
    p = pontos[k % len(pontos)]
    assume(math.hypot(p.mx, p.my) > 1e-9)
    assert aproveitamento_n_constante(s, n, p.mx, p.my) == pytest.approx(1.0, rel=TOL)


class _OraculoQuadratura:
    """Cálculo independente do motor (D-696): retângulo b × h com barras pontuais, concreto por quadratura adaptativa
    dupla (scipy `quad`, com as quebras do diagrama em ε = 0 e εc2 passadas como pontos), aço elastoplástico e o
    concreto descontado no lugar da barra. Materiais da NBR 6118:2023 escritos à mão: 8.2.10.1 (εc2, εcu, n,
    parábola-retângulo com 0,85·ηc·fcd; ηc da 2023 acima de 40 MPa), 8.3.5 e 8.3.6 (Es = 210 GPa, fyd = 500/1,15).
    Planos de ruína da 17.2.2 parametrizados por p ∈ [0, 2]: p ≤ 1, pivô A (barra mais tracionada com −10 ‰, borda
    comprimida de −10 ‰ a εcu); p > 1, pivô B (borda com εcu, a barra vai de −10 ‰ a 0). Basta para os domínios 2 a 4
    dos casos abaixo."""

    def __init__(self, b, h, fck, barras, phi):
        from scipy.integrate import quad
        from scipy.optimize import brentq
        self._quad, self._brentq = quad, brentq
        self.b, self.h, self.barras = b, h, barras
        fcd = fck * 1000.0 / 1.4
        self.sp = 0.85 * (1.0 if fck <= 40.0 else (40.0 / fck) ** (1.0 / 3.0)) * fcd
        self.ec2 = 2e-3 if fck <= 50.0 else 2e-3 + 0.085e-3 * (fck - 50.0) ** 0.53
        self.ecu = 3.5e-3 if fck <= 50.0 else 2.6e-3 + 35e-3 * ((90.0 - fck) / 100.0) ** 4
        self.n = 2.0 if fck <= 50.0 else 1.4 + 23.4 * ((90.0 - fck) / 100.0) ** 4
        self.fyd, self.es = 500e3 / 1.15, 210e6
        self.a_s = math.pi * (phi / 1000.0) ** 2 / 4.0

    def _sc(self, e):
        return 0.0 if e <= 0.0 else self.sp if e >= self.ec2 else self.sp * (1.0 - (1.0 - e / self.ec2) ** self.n)

    def _esforcos(self, a, gx, gy):
        b, h, q = self.b, self.h, self._quad

        def interna(x, peso):
            pts = [y for e in (0.0, self.ec2) if abs(gy) > 1e-14
                   for y in ((e - a - gx * x) / gy,) if -h / 2 < y < h / 2]
            return q(lambda y: self._sc(a + gx * x + gy * y) * peso(x, y), -h / 2, h / 2, points=pts or None,
                     epsabs=1e-12, epsrel=1e-12, limit=200)[0]

        xq = [x for e in (0.0, self.ec2) for yy in (-h / 2, h / 2) if abs(gx) > 1e-14
              for x in ((e - a - gy * yy) / gx,) if -b / 2 < x < b / 2]

        def externa(peso):
            return q(lambda x: interna(x, peso), -b / 2, b / 2, points=xq or None, epsabs=1e-11, epsrel=1e-12,
                     limit=200)[0]

        n, mx, my = externa(lambda x, y: 1.0), externa(lambda x, y: y), externa(lambda x, y: x)
        for x, y in self.barras:
            e = a + gx * x + gy * y
            f = (max(-self.fyd, min(self.fyd, self.es * e)) - self._sc(e)) * self.a_s
            n, mx, my = n + f, mx + f * y, my + f * x
        return n, mx, my

    def _plano(self, theta, p):
        c, s = math.cos(theta), math.sin(theta)
        zt = self.b / 2 * abs(c) + self.h / 2 * abs(s)
        za = min(x * c + y * s for x, y in self.barras)
        et, ea = (-10e-3 + p * (self.ecu + 10e-3), -10e-3) if p <= 1.0 else (self.ecu, -10e-3 * (2.0 - p))
        k = (et - ea) / (zt - za)
        return et - k * zt, k * c, k * s

    def ponto(self, theta, n_alvo):
        p = self._brentq(lambda p: self._esforcos(*self._plano(theta, p))[0] - n_alvo, 0.0, 1.999, xtol=1e-14)
        return self._esforcos(*self._plano(theta, p))

    def aproveitamento_do_meio(self, n_alvo, theta1, theta2):
        """Ponto médio dos pontos da curva nas direções θ1 e θ2 da linha neutra, dividido pelo raio da curva na
        direção dele (ponto da curva achado por bisseção em θ entre θ1 e θ2)."""
        _, mx1, my1 = self.ponto(theta1, n_alvo)
        _, mx2, my2 = self.ponto(theta2, n_alvo)
        if theta2 < theta1:                               # arco que passa por θ = 0
            theta2 += 2.0 * math.pi
        mx, my = 0.5 * (mx1 + mx2), 0.5 * (my1 + my2)
        beta = math.atan2(mx, my)
        th = self._brentq(lambda t: math.remainder(math.atan2(*self.ponto(t, n_alvo)[1:]) - beta, 2.0 * math.pi),
                          theta1, theta2, xtol=1e-13)
        _, mxm, mym = self.ponto(th, n_alvo)
        return math.hypot(mx, my) / math.hypot(mxm, mym)


@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.filterwarnings("ignore::scipy.integrate.IntegrationWarning")  # arredondamento nas quinas do diagrama
@pytest.mark.parametrize("caso", [
    # o caso que o Hypothesis achou no CI (28/11/2026): C80, domínio 4, ponto médio 0,0023 % fora
    dict(b=0.25, h=0.25, fck=80.0, phi=10.0, nx=0, ny=1, frac=0.3125, b1=0.0, b2=0.25),
    # o pior da busca aleatória: C20 perto da tração pura (domínio 2), a barra que fixa os −10 ‰ troca em θ = 0 e a
    # curva faz quina para dentro; ponto médio 1,6 % fora
    dict(b=0.295, h=0.203, fck=20.0, phi=12.5, nx=0, ny=2, frac=0.067, b1=-0.3490658503988659,
         b2=0.4363323129985824),
], ids=["C80-dominio-4", "C20-dominio-2"])
def test_curva_mx_my_nao_convexa_no_modelo_da_norma(caso):
    """A curva Mx-My do ELU da NBR 6118 tem trechos côncavos, e o motor os reproduz (D-696): o cálculo independente
    por quadratura dá o mesmo aproveitamento do ponto médio, acima de 1."""
    c = dict(caso)
    b1, b2, frac = c.pop("b1"), c.pop("b2"), c.pop("frac")
    s = _secao(**c)
    n = _n_de_trabalho(s, frac)
    r1, r2 = momento_resistente(s, n, b1), momento_resistente(s, n, b2)
    u_motor = aproveitamento_n_constante(s, n, 0.5 * (r1.mx + r2.mx), 0.5 * (r1.my + r2.my))
    oraculo = _OraculoQuadratura(c["b"], c["h"], c["fck"], [(br.x, br.y) for br in s.barras], c["phi"])
    u_indep = oraculo.aproveitamento_do_meio(n, r1.theta, r2.theta)
    assert u_indep > 1.0 + 1e-5                       # côncava de verdade, não arredondamento
    assert u_motor == pytest.approx(u_indep, rel=1e-6)


# ------------------------------------------------------------------------------------------------ 5
@given(b=DIM, h=DIM, fck=FCK, phi=BITOLA, nx=INTERM, ny=INTERM, frac=FRACAO,
       sx=st.sampled_from((-1, 1)), sy=st.sampled_from((-1, 1)))
def test_eixos_da_17_2_5_estao_no_contorno(b, h, fck, phi, nx, ny, frac, sx, sy):
    s = _secao(b, h, fck, phi, nx, ny)
    n = _n_de_trabalho(s, frac)
    mrx, mry = momentos_resistentes_eixos(s, n)
    assert aproveitamento_n_constante(s, n, sx * mrx, 0.0) == pytest.approx(1.0, rel=TOL)
    assert aproveitamento_n_constante(s, n, 0.0, sy * mry) == pytest.approx(1.0, rel=TOL)


@pytest.mark.norma("NBR 6118", "17.2.5")
@pytest.mark.filterwarnings("ignore::scipy.integrate.IntegrationWarning")
def test_reta_17_2_5_pode_sair_da_superficie():
    """Com a curva côncava em trechos, (|Mx|/MRd,xx) + (|My|/MRd,yy) = 1 pode ficar um pouco fora da superfície exata
    (D-696). Caso da busca aleatória: 20 × 35 cm, 12φ20, C70, domínio 4, t = 11/12 da reta: 0,064 % fora, confirmado
    pelo cálculo independente (MRd,xx, MRd,yy e o raio na direção do ponto, todos pela quadratura)."""
    s = _secao(0.203, 0.352, 70.0, 20.0, 3, 1)
    n = _n_de_trabalho(s, 0.423)
    t = 11.0 / 12.0
    mrx, mry = momentos_resistentes_eixos(s, n)
    u_motor = aproveitamento_n_constante(s, n, t * mrx, (1.0 - t) * mry)
    o = _OraculoQuadratura(0.203, 0.352, 70.0, [(br.x, br.y) for br in s.barras], 20.0)
    mrx_i, mry_i = o.ponto(math.pi / 2, n)[1], o.ponto(0.0, n)[2]      # compressão em +y dá Mx; em +x dá My
    assert (mrx, mry) == (pytest.approx(mrx_i, rel=1e-6), pytest.approx(mry_i, rel=1e-6))
    mx, my = t * mrx_i, (1.0 - t) * mry_i
    beta = math.atan2(mx, my)
    th = o._brentq(lambda th: math.atan2(*o.ponto(th, n)[1:]) - beta, 0.0, math.pi / 2, xtol=1e-13)
    _, mxr, myr = o.ponto(th, n)
    u_indep = math.hypot(mx, my) / math.hypot(mxr, myr)
    assert u_indep > 1.0 + 1e-4
    assert u_motor == pytest.approx(u_indep, rel=1e-6)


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
