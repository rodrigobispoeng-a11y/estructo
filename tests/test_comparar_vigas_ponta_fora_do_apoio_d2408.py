"""VI.11d2e (D-2408): pontas do trecho rígido um pouco fora do apoio da viga (pilar girado por lance).

Caso da V7 do Piso 2 no P8 da transição (TRANS-16): o apoio da viga vem do lance de cima, 60×30 girado, com 0,30 na
direção da viga (s = 5,85 a 6,15, eixo 6,00); o elo rígido do pórtico vem do lance de baixo, 30×70 (face a 0,35 do
eixo, 0,35 − 0,3·0,50 = 0,20), então as estações vizinhas do eixo são 5,80 e 6,20, fora do apoio. O TQS mede o vão
até a ponta efetiva (largura do apoio 0,70 no VGESFS).

Oráculo à mão: diagrama ELU com V = −112 kN em 5,80 e +70 kN em 6,20, M = −163 kN·m nas duas pontas.
- Pontas: (5,80, 6,20); o vão 1 vai de 0,10 a 5,80 e o vão 2 de 6,20 a 9,90.
- Reação: salto entre as pontas, 70 − (−112) = 182 kN ÷ 1,4 = 130 kN (igual à regra VI.10b das estações vizinhas).
- Uma estação a mais de meia largura além da face (5,60, 0,25 fora do apoio de 0,30) não é ponta: None, como antes.
"""
from types import SimpleNamespace

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.vigas.esforcos import ELU, SOLVER, DiagramaViga, EsforcoViga

P1 = SimpleNamespace(nome="P1", s0=0.0, s1=0.20)
P8 = SimpleNamespace(nome="P8", s0=5.85, s1=6.15)
P9 = SimpleNamespace(nome="P9", s0=9.80, s1=10.0)
XS = (0.10, 3.0, 5.80, 6.20, 8.0, 9.90)
D = DiagramaViga("ELU1", ELU, XS, (0.0, 60.0, -163.0, -163.0, 20.0, 0.0), (80.0, 0.0, -112.0, 70.0, 0.0, -50.0))


def test_pontas_logo_fora_do_apoio_sao_as_pontas_do_trecho_rigido():
    assert cv._pontas_rigidas(XS, P8) == (5.80, 6.20)
    vao1 = SimpleNamespace(apoio_esq=P1, apoio_dir=P8, s0=0.0, s1=6.0)
    vao2 = SimpleNamespace(apoio_esq=P8, apoio_dir=P9, s0=6.0, s1=9.9)
    assert cv._trecho_eixo(vao1, XS) == pytest.approx((0.10, 5.80))
    assert cv._trecho_eixo(vao2, XS) == pytest.approx((6.20, 9.90))


def test_estacao_longe_do_apoio_nao_e_ponta():
    assert cv._pontas_rigidas((0.10, 5.60, 6.20, 9.90), P8) is None


def test_reacao_pelo_salto_entre_as_pontas_fora_do_apoio():
    vp = SimpleNamespace(entrada=SimpleNamespace(apoios=[P8]), esforco=EsforcoViga("v", SOLVER, (D,)))
    assert cv._reacoes_estructo(vp, 1.4)["P8"][0] == pytest.approx((130.0, 130.0))
