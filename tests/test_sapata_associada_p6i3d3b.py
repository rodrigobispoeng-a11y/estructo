"""P.6i3d3b (parte 1, Q.9g4): flexão longitudinal da sapata associada como viga apoiada no solo, com a armadura
superior entre os pilares. Sem Qt.

Oráculo (cálculo à mão, viga de fundação de Bastos, «Sapatas de fundação», 2019, cap. 3, sapata associada: a base
como viga invertida sob a reação do solo, carregada pelos pilares):
- base reta B = 1,50 m (x) × L = 6,00 m (y), h = 0,80 m; pilares de 0,40 m ao longo de y centrados em y = ±2,00 m,
  N = 900 kN cada; peso próprio P = 25·1,5·6·0,8 = 180 kN, centrado. Resultante 1980 kN no centro: q = 1980/9 = 220 kPa
  uniforme; reação líquida (q − g) = 220 − 180/9 = 200 kPa, ou w = 200·1,5 = 300 kN/m ao longo de y.
- pilar como carga distribuída na largura dele: 900/0,40 = 2250 kN/m entre y = −2,2 e −1,8 (e +1,8 e +2,2).
- no meio (y = 0), pela parte de baixo: reação 300·3 = 900 kN a 1,5 m → +1350 kN·m; pilar 900 kN a 2,0 m → −1800 kN·m;
  M = −450 kN·m (tração em cima).
- momento positivo máximo onde V = 0 dentro do pilar: 300·(s + 3) = 2250·(s + 2,2) → s = −4050/1950 = −2,076923;
  M = 150·(s + 3)² − 1125·(s + 2,2)² = 150·0,923077² − 1125·0,123077² = 127,8107 − 17,0414 = 110,769 kN·m.
- armadura superior (NBR 6118:2023, 17.2.2, bloco retangular), C25 e CA-50, Md = 450 kN·m, b = 1,50 m (a compressão
  embaixo, na largura toda), d = 0,80 − 0,05 − 0,0125/2 = 0,74375 m: σcd = 0,85·25000/1,4 = 15178,57 kPa;
  λx = d − √(d² − 2·Md/(σcd·b)) = 0,74375 − √(0,553164 − 0,039529) = 0,74375 − 0,716683 = 0,027067 m;
  As = Md/(fyd·(d − λx/2)) = 450/(434782,6·0,730217) = 1,41738e-3 m² = 14,17 cm².
"""
import math

import pytest

from estructo.fundacoes.sapatas import associada as sa
from estructo.fundacoes.sapatas import contato as ct
from estructo.fundacoes.sapatas import flexao as fx

B, L, H = 1.5, 6.0, 0.8
P = 25 * B * L * H                                  # 180 kN
PILARES = [((-0.2, 0.2, -2.2, -1.8), 900.0), ((-0.2, 0.2, 1.8, 2.2), 900.0)]


def _caso():
    forma = fx.Forma(B, L, H, H, (-B / 2, B / 2, -L / 2, L / 2))
    contato = ct.resolver(B, L, 1800.0 + P, 0.0, 0.0)
    return forma, contato


def test_momentos_da_viga_de_fundacao_a_mao():
    forma, contato = _caso()
    assert sa.momento_no_corte(forma, contato, P, PILARES, 1, 0.0) == pytest.approx(-450.0, rel=1e-9)
    s = -4050 / 1950
    assert sa.momento_no_corte(forma, contato, P, PILARES, 1, s) == pytest.approx(110.769, abs=1e-3)
    d = sa.diagrama(forma, contato, P, PILARES, 1, n=2001)
    assert d.minimo[1] == pytest.approx(-450.0, rel=1e-6) and d.minimo[0] == pytest.approx(0.0, abs=1e-9)
    assert d.maximo[1] == pytest.approx(110.769, abs=0.05)
    assert abs(d.maximo[0]) == pytest.approx(2.0769, abs=5e-3)
    # simetria e bordas livres: M = 0 nas pontas
    assert sa.momento_no_corte(forma, contato, P, PILARES, 1, -L / 2) == pytest.approx(0.0, abs=1e-9)
    assert sa.momento_no_corte(forma, contato, P, PILARES, 1, 1.0) == pytest.approx(
        sa.momento_no_corte(forma, contato, P, PILARES, 1, -1.0), rel=1e-9)


def test_armadura_superior_entre_os_pilares_a_mao():
    forma, contato = _caso()
    mat = fx.Materiais(25.0, 500.0)
    r = sa.armadura_longitudinal(forma, contato, P, PILARES, 1, mat, cobrimento=0.05, phi_mm=12.5)
    assert r.Md_superior == pytest.approx(450.0, rel=1e-6)
    sigma = 0.85 * 25000 / 1.4
    d = 0.8 - 0.05 - 0.0125 / 2
    lx = d - math.sqrt(d * d - 2 * 450.0 / (sigma * B))
    assert r.superior.As == pytest.approx(450.0 / (500000 / 1.15 * (d - lx / 2)), rel=1e-9)
    assert r.superior.As == pytest.approx(14.17e-4, rel=1e-3)
    assert r.superior.requerida >= r.superior.As_min


def test_armadura_inferior_a_mao():
    """Inferior para o maior momento positivo, Md = 110,769 kN·m (oráculo acima), b = 1,50, d = 0,74375:
    λx = 0,74375 − √(0,553164 − 2·110,769/(15178,57·1,5)) = 0,74375 − √(0,543434) = 0,74375 − 0,737180 = 0,006570 m;
    As = 110,769/(434782,6·(0,74375 − 0,003285)) = 3,4402e-4 m², abaixo do As,mín da Tabela 17.3 (C25: 0,150 %):
    0,0015·1,5·0,8 = 18,0 cm², que governa."""
    forma, contato = _caso()
    r = sa.armadura_longitudinal(forma, contato, P, PILARES, 1, fx.Materiais(25.0, 500.0), 0.05, 12.5)
    assert r.Md_inferior == pytest.approx(110.769, abs=0.05)
    assert r.inferior.As == pytest.approx(3.4402e-4, rel=2e-3)
    assert r.inferior.As_min == pytest.approx(0.0015 * 1.5 * 0.8, rel=1e-9)
    assert r.inferior.requerida == pytest.approx(r.inferior.As_min)
