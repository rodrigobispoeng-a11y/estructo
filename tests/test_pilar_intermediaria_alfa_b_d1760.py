"""D-1760 (11/12/2026, P3 da OBRA-3): na flexão oblíqua, a seção intermediária leva αb·M1d,A + M2 em cada direção,
sem o «≥ M1d,A» (que fica coberto pelas seções de topo e base, com os momentos reais de cada extremo), critério
`pilares_intermediaria_alfa_b`, como o TQS Pilar: no LISPESP.LST do P3 da OBRA-3 (lance 3, Vd = 33,7 tf) a seção M
tem 0,4·M_A em cada direção (206 = 0,4·515 e 213 = 0,4·533 tf·cm) com os extremos (−444; 533) no topo e (515; −348) na
base. Antes, com o Md,tot (com o piso M1d,A) nas duas direções, a intermediária juntava o Mx do topo com o My da base.

Oráculo à mão, sem o código do Estructo (NBR 6118:2023, 15.8.2 e 15.8.3.3.2; 11.3.3.4.3):
seção 20 × 50 (b = 0,20 m em x, h = 0,50 m em y), fck 25 (fcd = 17 857,1 kPa), Nd = 500 kN nos dois extremos.
- Direção x (momento Mx, altura 0,50): topo 40, base −20 kN·m (curvatura dupla) → M_A = 40, αb = 0,6 − 0,4·20/40 =
  0,40 (limite); M1d,mín = 500·(0,015 + 0,03·0,50) = 15 < 40; e1/h = 40/500/0,50 = 0,16 → λ1 = (25 + 12,5·0,16)/0,40 =
  67,5.
- Direção y (momento My, altura 0,20): topo −10, base 30 → M_A = 30, αb = 0,6 − 0,4·10/30 = 0,4667; M1d,mín =
  500·(0,015 + 0,006) = 10,5 < 30; e1/h = 30/500/0,20 = 0,30 → λ1 = (25 + 3,75)/0,4667 = 61,61.
Caso A, ℓe = 2,50 m: λx = 2,5·√12/0,5 = 17,32 e λy = 2,5·√12/0,2 = 43,30, ambas dispensadas →
  intermediária (0,40·40; 0,4667·30) = (16,00; 14,00), com o sinal do M_A de cada direção (+, +); antes (40; 30).
Caso B, ℓe = 5,00 m, curvatura aproximada: λx = 34,64 < 67,5 (dispensa) e λy = 86,60 > 61,61: ν = 500/(0,10·17 857,1)
  = 0,28, 1/r = 0,005/(0,20·0,78) = 0,03205 > 0,005/0,20 = 0,025 → 0,025; M2 = 500·5²/10·0,025 = 31,25;
  intermediária (16,00; 14,00 + 31,25 = 45,25); antes (40; 45,25).
Topo e base continuam com os momentos reais: (40; −10) e (−20; 30).
As seções saem no sistema do núcleo (`EsforcoPilar.no_nucleo`: Mx do núcleo = −Mx com a seção a 0°), por isso o
sinal de Mx aparece trocado nas comparações.
"""
import math

import pytest

from estructo import criterios as cr
from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.modelo import Criterio
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.obliqua import METODO_CURVATURA, METODO_KAPPA_ITERATIVO
from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
from estructo.pilares.pilar_padrao import curvatura_aproximada, kappa_aproximado_iterativo
from estructo.pilares.secoes_lance import BASE, INTERMEDIARIA, TOPO, analisar_lance_pilar_padrao

ND = 500.0
AB_X, AB_Y = 0.40, 0.6 - 0.4 * 10.0 / 30.0
M2_B = 500 * 5.0 ** 2 / 10 * 0.025


def _lance(le):
    sec = SecaoConcreto.retangular(Concreto(25), 0.20, 0.50,
                                   [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.21, 0.21)])
    return LancePilar("L1", le, 0.0, le, le, sec)


def _secoes(le, metodo, alfa_b):
    es = [EsforcoPilar("P1", "L1", "topo", le, "C1", N=ND, Mx=40.0, My=-10.0),
          EsforcoPilar("P1", "L1", "base", 0.0, "C1", N=ND, Mx=-20.0, My=30.0)]
    secoes, _ = analisar_lance_pilar_padrao(_lance(le), es, 0.0, metodo=metodo, verificar=False,
                                            minimo_so_envoltoria=True, intermediaria_alfa_b=alfa_b)
    por = {}
    for s in secoes:
        por.setdefault(s.estacao, []).append((s.mx, s.my))
    return por


def test_oraculos():
    assert AB_Y == pytest.approx(0.46667, abs=1e-5)
    assert (25 + 12.5 * 0.30) / AB_Y == pytest.approx(61.61, abs=0.01)
    assert 2.5 * math.sqrt(12) / 0.2 < 61.61 < 5.0 * math.sqrt(12) / 0.2
    assert 5.0 * math.sqrt(12) / 0.5 < 67.5
    assert M2_B == pytest.approx(31.25)


@pytest.mark.parametrize("metodo", [METODO_CURVATURA, METODO_KAPPA_ITERATIVO])
def test_caso_a_dispensada_nas_duas(metodo):
    novo = _secoes(2.5, metodo, True)
    assert novo[INTERMEDIARIA] == [(pytest.approx(-AB_X * 40.0), pytest.approx(AB_Y * 30.0))]
    antes = _secoes(2.5, metodo, False)
    assert antes[INTERMEDIARIA] == [(pytest.approx(-40.0), pytest.approx(30.0))]
    for por in (novo, antes):
        assert por[TOPO] == [(-40.0, -10.0)] and por[BASE] == [(20.0, 30.0)]


def test_caso_b_segunda_ordem_numa_direcao():
    novo = _secoes(5.0, METODO_CURVATURA, True)
    assert novo[INTERMEDIARIA] == [(pytest.approx(-16.0), pytest.approx(AB_Y * 30.0 + M2_B))]
    antes = _secoes(5.0, METODO_CURVATURA, False)
    assert antes[INTERMEDIARIA] == [(pytest.approx(-40.0), pytest.approx(AB_Y * 30.0 + M2_B))]


def test_piso_m1d_a_no_pilar_padrao():
    # αb·M1d,A + M2 abaixo do M1d,A: com o piso volta o M1d,A; sem o piso, a soma (15.8.3.3.2)
    kw = dict(nd=ND, h=0.20, ac=0.10, fcd=25000 / 1.4, le=1.0, lam=1.0 * math.sqrt(12) / 0.2, m1d_a=30.0, alfa_b=0.4)
    m2 = ND * 1.0 / 10 * 0.025
    assert curvatura_aproximada(**kw).md_tot == pytest.approx(30.0)
    assert curvatura_aproximada(**kw, piso_m1d_a=False).md_tot == pytest.approx(12.0 + m2)
    kw.pop("le")
    sem = kappa_aproximado_iterativo(**kw, piso_m1d_a=False).md_tot
    assert 12.0 < sem < 30.0
    assert kappa_aproximado_iterativo(**kw).md_tot == pytest.approx(30.0)


def test_criterio_padrao_como_o_tqs():
    d = cr.POR_CHAVE["pilares_intermediaria_alfa_b"]
    assert d.padrao is True
    assert opcoes_dos_criterios().intermediaria_alfa_b is True
    assert OpcoesPilar().kw_lance()["intermediaria_alfa_b"] is True
    o = opcoes_dos_criterios([Criterio("pilares_intermediaria_alfa_b", False)])
    assert o.kw_lance()["intermediaria_alfa_b"] is False
