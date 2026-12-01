"""Chamadas e cotas do Detalhe BIM nos ferros em 3D (pedido do Eng. Rodrigo de 30/11 e 01/12/2026). Oráculos à mão:

- 5 estribos ø6,3 da marca 3 em x = 0; 0,15; 0,30; 0,45; 0,60 m → espaçamento 0,15 m → «5 N3 ø6,3 c/15»; a âncora é o
  meio do maior reto do estribo do meio (x = 0,30).
- 3 barras ø16 da marca 1 (y = 0,04; 0,10; 0,16: 3 barras com passos iguais de 6 cm) → «3 N1 ø16 c/6»; 2 barras ø10 →
  «2 N2 ø10» (menos de 3: sem c/); passos 0,10 e 0,20 → desiguais, sem c/.
- Prisma 20 × 50 cm com 448 cm de extrusão → cotas «448», «20», «50», linhas de cota a 0,20 m da face.
- Tela: duas âncoras à direita do meio com y = 100 e 98 e altura 10 → o segundo sublinhado desce para 100 − 19 = 81.
"""
from __future__ import annotations

import math

import pytest

from estructo.colisao import anotacoes3d as an
from estructo.colisao.barra3d import Barra3D
from estructo.colisao.hospedeiro import Prisma


def _estribo(x, marca=3, k=0):
    return Barra3D(f"E{k}", ((x, 0.03, 0.03), (x, 0.17, 0.03), (x, 0.17, 0.47), (x, 0.03, 0.47)), 6.3,
                   fechada=True, papel="estribo", marca=marca, elemento="V1")


def _long(y, phi=16.0, marca=1, k=0):
    return Barra3D(f"L{marca}-{k}", ((0.0, y, 0.04), (4.0, y, 0.04)), phi, marca=marca, elemento="V1")


def test_chamada_dos_estribos_com_espacamento():
    est = [_estribo(0.15 * i, k=i) for i in range(5)]
    assert an.espacamento(est) == pytest.approx(0.15)
    c = an.chamadas(est)
    assert [x.texto for x in c] == ["5 N3 ø6,3 c/15"]
    assert c[0].ancora[0] == pytest.approx(0.30)
    assert c[0].ancora[2] == pytest.approx(0.25)          # meio do maior reto (vertical, 0,03 a 0,47)


def test_chamada_das_longitudinais():
    barras = [_long(0.04, k=0), _long(0.10, k=1), _long(0.16, k=2),
              _long(0.05, 10.0, 2, 0), _long(0.15, 10.0, 2, 1)]
    textos = [x.texto for x in an.chamadas(barras)]
    assert textos == ["3 N1 ø16 c/6", "2 N2 ø10"]
    desiguais = [_long(0.0, k=0), _long(0.10, k=1), _long(0.30, k=2)]
    assert an.espacamento(desiguais) is None
    assert an.chamadas(desiguais)[0].texto == "3 N1 ø16"


def test_cotas_do_prisma():
    h = Prisma("V1", ((0.0, 0.0), (0.20, 0.0), (0.20, 0.50), (0.0, 0.50)), 4.48,
               eixo_u=(0.0, 1.0, 0.0), eixo_v=(0.0, 0.0, 1.0))      # w = u × v = x
    cs = an.cotas([h])
    assert [c.texto for c in cs] == ["448", "20", "50"]
    a, b = cs[0].linha
    assert math.dist(a, b) == pytest.approx(4.48)
    assert math.dist(cs[0].a, a) == pytest.approx(math.hypot(0.20, 0.20))
    assert math.dist(*cs[1].linha) == pytest.approx(0.20) and math.dist(*cs[2].linha) == pytest.approx(0.50)
    ch = cs[1].chamadas()
    assert math.dist(*ch[0]) == pytest.approx(0.20)       # da folga até além da linha: 0,20 m
    assert an.texto_cm(0.125) == "12,5" and an.texto_cm(4.48) == "448"


def test_chamadas_na_tela_sem_cruzar():
    caixa = (100.0, 0.0, 300.0, 200.0)
    ancoras = [(250.0, 100.0), (260.0, 98.0), (120.0, 150.0)]
    t = an.dispor_chamadas(ancoras, [60.0, 40.0, 50.0], caixa, 10.0, folga=12.0)
    assert t[0].linha[-1][1] == pytest.approx(100.0)
    assert t[1].linha[-1][1] == pytest.approx(81.0)       # 100 − 1,9 × 10
    assert t[0].linha[1][0] == pytest.approx(312.0) and t[0].linha[2][0] == pytest.approx(372.0)
    assert t[2].linha[1][0] == pytest.approx(88.0) and t[2].linha[2][0] == pytest.approx(38.0)   # à esquerda
    for c in t:
        assert c.linha[0] in ancoras
        assert c.texto_origem[1] == pytest.approx(c.linha[-1][1] + 4.0)    # texto 0,4 × altura acima do sublinhado
        assert not (caixa[0] < c.texto_origem[0] < caixa[2])


def test_chamadas_nao_saem_da_janela():
    t = an.dispor_chamadas([(250.0, 100.0), (120.0, 50.0)], [60.0, 50.0], (100.0, 0.0, 300.0, 200.0), 10.0,
                           folga=12.0, largura_tela=340.0)
    assert t[0].linha[2][0] == pytest.approx(328.0)       # 340 − 12: encosta na borda direita
    assert t[0].linha[1][0] == pytest.approx(268.0)
    assert t[1].linha[2][0] == pytest.approx(38.0)        # à esquerda já cabia (100 − 12 − 50)


def test_cota_na_tela_texto_legivel_e_afastado():
    c = an.cota_na_tela((200.0, 0.0), (0.0, 0.0), [], 30.0, 10.0)
    assert c.angulo == pytest.approx(0.0)                 # da direita para a esquerda: o texto não vira
    assert c.texto_origem == pytest.approx((85.0, 5.0))
    tique = c.tracos[1]
    assert abs(tique[1][0] - tique[0][0]) == pytest.approx(abs(tique[1][1] - tique[0][1]))   # 45°
    v = an.cota_na_tela((0.0, 0.0), (0.0, -100.0), [], 20.0, 10.0)
    assert v.angulo == pytest.approx(math.pi / 2)


def test_chamada_manual_da_barra_clicada():
    """Só manual (Eng. Rodrigo, 01/12/2026): o texto é o do grupo todo e a âncora é a barra clicada."""
    est = [_estribo(0.15 * i, k=i) for i in range(5)]
    c = an.chamada_da_barra(est, "E1", posicao=(0.2, -0.5, 0.9))
    assert c.texto == "5 N3 ø6,3 c/15" and c.ancora[0] == pytest.approx(0.15) and c.posicao == (0.2, -0.5, 0.9)
    assert an.chamada_da_barra(est, "nada") is None
    # na tela: texto à direita do ponto quando o ponto está à direita da âncora, e à esquerda no contrário
    d = an.chamada_na_tela((100.0, 100.0), (150.0, 140.0), 60.0, 10.0)
    assert d.linha == ((100.0, 100.0), (150.0, 140.0), (210.0, 140.0)) and d.texto_origem == pytest.approx((150, 144))
    e = an.chamada_na_tela((100.0, 100.0), (50.0, 60.0), 60.0, 10.0)
    assert e.linha[-1] == (-10.0, 60.0) and e.texto_origem[0] == pytest.approx(-10.0)
    assert an.caixa_do_texto(d, 60.0, 10.0) == pytest.approx((150.0, 138.0, 210.0, 156.0))


def test_cota_manual_de_tres_cliques():
    """a = (0,0,0), b = (0,0,3); a linha passa por p = (0,0,5 + 1 em x): o afastamento perpendicular é (1, 0, 0) (a parte
    ao longo de a→b não conta) e o texto é 300 cm."""
    c = an.cota_manual((0.0, 0.0, 0.0), (0.0, 0.0, 3.0), (1.0, 0.0, 5.0))
    assert c.texto == "300" and c.deslocamento == pytest.approx((1.0, 0.0, 0.0))
    assert c.linha[1] == pytest.approx((1.0, 0.0, 3.0))
    assert an.cota_manual((1.0, 1.0, 1.0), (1.0, 1.0, 1.0), (0.0, 0.0, 0.0)) is None
    assert an.cota_manual((0, 0, 0), (0.125, 0, 0), (0, 1, 0)).texto == "12,5"
