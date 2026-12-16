"""VI.11z16: no apoio EXTREMO o comparador lê o vão até o eixo efetivo, não até o eixo do pilar.

Com o trecho rígido da viga no pilar (D-1078), o diagrama do apoio extremo termina na ponta do elo rígido
(face − 0,3·h) e não há estação do outro lado, então o comparador caía no eixo do pilar e espalhava os 13 pontos
num vão mais longo que o do TQS (obra-padrão, V1 vão 4 do Piso 2: 4,90 m contra 4,75 m da VGESFS; Mk mín no ponto
11/12 −25,09 contra −20,82 kN·m nas quatro plantas).

Oráculo à mão (NBR 6118:2023, 14.6.2.4: a_i = menor de t/2 e 0,3·h, medido da face para dentro do vão):
- P1 extremo de −0,075 a 0,325 (t = 0,40, eixo 0,125), viga h = 0,50: a = min(0,20; 0,15) = 0,15 →
  eixo efetivo 0,325 − 0,15 = 0,175.
- P5 extremo de 19,70 a 20,30 (t = 0,60, eixo 20,00): a = min(0,30; 0,15) = 0,15 → eixo efetivo 19,70 + 0,15 = 19,85.
- Vão 1 (P1 a P2, P2 de 4,80 a 5,20 com pontas 4,90 e 5,10): 0,175 a 4,90 = 4,725 m (VGESFS do TQS: 4,725).
- Vão 4 (P4 de 14,80 a 15,20, pontas 14,90 e 15,10, a P5): 15,10 a 19,85 = 4,75 m (VGESFS do TQS: 4,75).
"""
from types import SimpleNamespace

import pytest

from estructo.tqs import comparar_vigas as cv

P1 = SimpleNamespace(nome="P1", s0=-0.075, s1=0.325)
P2 = SimpleNamespace(nome="P2", s0=4.80, s1=5.20)
P4 = SimpleNamespace(nome="P4", s0=14.80, s1=15.20)
P5 = SimpleNamespace(nome="P5", s0=19.70, s1=20.30)
XS = (0.175, 2.5, 4.90, 5.10, 10.0, 14.90, 15.10, 17.5, 19.85)


def test_vao_extremo_ate_o_eixo_efetivo():
    vao1 = SimpleNamespace(apoio_esq=P1, apoio_dir=P2, s0=0.0, s1=5.0)
    vao4 = SimpleNamespace(apoio_esq=P4, apoio_dir=P5, s0=15.0, s1=20.0)
    a, b = cv._trecho_eixo(vao1, XS)
    assert (a, b) == pytest.approx((0.175, 4.90))
    assert b - a == pytest.approx(4.725)
    a, b = cv._trecho_eixo(vao4, XS)
    assert (a, b) == pytest.approx((15.10, 19.85))
    assert b - a == pytest.approx(4.75)


def test_extremo_com_estacao_no_eixo_ou_do_lado_de_fora_fica_como_antes():
    # estação no eixo (sem trecho rígido): eixo do pilar
    vao = SimpleNamespace(apoio_esq=P1, apoio_dir=P2, s0=0.0, s1=5.0)
    assert cv._trecho_eixo(vao, (0.125, 2.5, 4.90, 5.10)) == pytest.approx((0.125, 4.90))
    # barra que começa dentro do pilar ANTES do eixo (lado de fora): não é ponta de trecho rígido
    assert cv._trecho_eixo(vao, (0.045, 0.379, 2.5, 4.90, 5.10)) == pytest.approx((0.125, 4.90))
    # sem diagrama: eixo a eixo
    assert cv._trecho_eixo(vao) == pytest.approx((0.125, 5.0))
