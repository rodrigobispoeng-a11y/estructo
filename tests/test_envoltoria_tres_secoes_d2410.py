"""D-2410 (20/12/2026): cada um dos 13 pontos da envoltória da viga de transição sai das TRÊS seções da janela de
±Δ/2 (as duas pontas e o próprio ponto), não do extremo contínuo dentro dela, como o TEV do TQS.

Achado (obra-padrão, Transição V5, PRJ-0003.TEV × combinações 13–22 e 26–35 do FOR0001.RSX, momentos montados barra a
barra com as cargas do .POR): o vão de eixo a eixo em 24 partes; o MMX/MMN de cada ponto k é o extremo das seções 2k−1,
2k e 2k+1. Nos vãos 1, 3 e 4, 39 de 39 pontos a 0,0005 tf·m; o máximo contínuo da janela dava 2,408 × 2,362 tf·m no
vão 3 (o «Mk+ máx» 23,65 × 23,16 kN·m da meta apertada).

Oráculo à mão: envoltória y(x) = x·(6 − x) − 5 amostrada de 0,25 em 0,25 m em [0; 6]; ponto x = 2,6, Δ = 1,0 → janela
[2,1; 3,1]:
- y(2,0) = 3; y(2,25) = 3,4375; y(2,5) = 3,75; y(2,75) = 3,9375; y(3,0) = 4; y(3,25) = 3,9375;
- seção 2,1: 3 + 0,4·0,4375 = 3,175; seção 2,6: 3,75 + 0,4·0,1875 = 3,825; seção 3,1: 4 − 0,4·0,0625 = 3,975;
- máximo = 3,975 (a amostra x = 3,0, com y = 4, fica de fora); mínimo = 3,175.
"""
from __future__ import annotations

import pytest

from estructo.vigas import dimensionamento as dm

XS = [0.25 * i for i in range(25)]
YS = [x * (6.0 - x) - 5.0 for x in XS]


def test_tres_secoes_da_janela_a_mao():
    assert dm.valor_na_janela(XS, YS, 2.6, 0.0, 6.0, 1.0, False) == pytest.approx(3.975)
    assert dm.valor_na_janela(XS, YS, 2.6, 0.0, 6.0, 1.0, True) == pytest.approx(3.175)


def test_ponto_na_ponta_do_trecho():
    # ponto x = 0 com Δ = 1,0: seções 0 (lado de dentro) e 0,5; mínimo = y(0) = −5, máximo = y(0,5) = −2,25
    assert dm.valor_na_janela(XS, YS, 0.0, 0.0, 6.0, 1.0, True) == pytest.approx(-5.0, abs=1e-4)
    assert dm.valor_na_janela(XS, YS, 0.0, 0.0, 6.0, 1.0, False) == pytest.approx(-2.25)
