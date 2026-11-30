"""Arranjo das placas e abertura do cabo em camadas (protensao_detalhe.py).

Oráculos: o corte "ANC. ATIVA / ANC. PASSIVA" da prancha 006 (V503 e V514) e contas à mão com as
regras D50 a D57 combinadas com o Rodrigo em 02/11/2026, escritas em cada teste."""


import pytest

from estructo.protensao.vigacalc import protensao_detalhe as pd


def test_arranjo_V503_igual_a_prancha():
    # prancha 006: 4 placas em pé, 2 por camada, eixos a 5,5 / 8 / 5,5 e camadas 32,5 e 17,5
    a = pd.arranjo_placas(19, 50, 4, 25)
    assert not a.deitada
    assert a.camadas == [32.5, 17.5]
    assert sorted(a.placas) == [(5.5, 17.5), (5.5, 32.5), (13.5, 17.5), (13.5, 32.5)]


def test_arranjo_V514_igual_a_prancha():
    # prancha 006 e croqui do Rodrigo: 27,5 / 15 / 27,5 em h = 70
    assert pd.arranjo_placas(19, 70, 4, 35).camadas == [42.5, 27.5]


def test_em_pe_ganha_quando_fica_mais_perto_do_cabo():
    # à mão, bw = 19: deitada cabe 1 por camada (6,5 + 2 = 8,5 de cada lado, 17 <= 19) e 4 camadas
    # a 8 cm dão ±12 cm; em pé, 2 x 2 a 15 cm dão ±7,5 cm -> em pé
    a = pd.arranjo_placas(19, 70, 4, 35)
    assert a.excentricidade(35) == pytest.approx(7.5)
    d = pd.arranjo_placas(19, 70, 4, 35, deitada=True)
    assert d.camadas == [47.0, 39.0, 31.0, 23.0]
    assert d.excentricidade(35) == pytest.approx(12)


def test_empate_fica_com_a_deitada():
    # bw = 40, 2 placas: em pé (8 cm) e deitada (15 cm) cabem numa camada só, excentricidade 0
    a = pd.arranjo_placas(40, 50, 2, 25)
    assert a.deitada and a.camadas == [25]
    assert [z for z, _ in a.placas] == [12.5, 27.5]


def test_viga_baixa_so_cabe_deitada():
    # h = 15: em pé o eixo precisa de 6,5 + 2 = 8,5 cm do topo e do fundo (15 < 17)
    a = pd.arranjo_placas(19, 15, 1, 7.5)
    assert a.deitada


def test_grupo_empurrado_para_dentro():
    # cabo a 12 cm do fundo, 2 camadas em pé: a de baixo iria a 4,5 < 8,5 -> sobe para 8,5
    a = pd.arranjo_placas(19, 50, 4, 12)
    assert a.camadas == [23.5, 8.5] and a.deslocado


def test_nao_cabe():
    with pytest.raises(ValueError):
        pd.arranjo_placas(8, 12, 2, 6)


@pytest.mark.parametrize("n, bw, h, ordenada", [
    (1, 19, 50, 25), (2, 19, 50, 25), (3, 19, 50, 25), (6, 19, 70, 35), (8, 30, 90, 45),
    (5, 40, 60, 20),
])
def test_qualquer_numero_de_cordoalhas(n, bw, h, ordenada):
    # o arranjo coloca as n placas dentro das folgas (D52) e respeita os espaçamentos (D51/D53)
    a = pd.arranjo_placas(bw, h, n, ordenada)
    assert len(a.placas) == n
    larg, alt = (13, 5.6) if a.deitada else (5.6, 13)
    sh, sv = (15, 8) if a.deitada else (8, 15)
    for z, o in a.placas:
        assert z - larg / 2 >= 2 - 1e-9 and bw - z - larg / 2 >= 2 - 1e-9
        assert o - alt / 2 >= 2 - 1e-9 and h - o - alt / 2 >= 2 - 1e-9
    for i, (z1, o1) in enumerate(a.placas):
        for z2, o2 in a.placas[i + 1:]:
            assert abs(z1 - z2) >= sh - 1e-9 or abs(o1 - o2) >= sv - 1e-9
    # e o detalhamento ao longo da viga funciona com esse arranjo
    medio = [(0, ordenada), (300, 8), (600, ordenada)]
    det = pd.detalhar(medio, bw, h, n)
    assert len(det.camadas) == len(a.camadas)


def test_encontro_variavel():
    medio = [(0, 25), (300, 5), (600, 25)]
    curto = pd.detalhar(medio, 19, 50, 4, desvio_inicio=120)
    longo = pd.detalhar(medio, 19, 50, 4, desvio_inicio=260, desvio_fim=150)
    # cabo médio em reta de 25 (x = 0) a 5 (x = 300): no encontro, a camada está nele
    assert curto.camadas[0].ordenada(120) == pytest.approx(25 - 20 * 120 / 300)
    assert longo.camadas[0].ordenada(260) == pytest.approx(25 - 20 * 260 / 300)
    assert longo.camadas[0].ordenada(600 - 150) == pytest.approx(5 + 20 * 150 / 300)
    # encontro mais longe: a camada de cima desce mais devagar
    assert longo.camadas[0].ordenada(110) > curto.camadas[0].ordenada(110)
    with pytest.raises(ValueError):
        pd.detalhar(medio, 19, 50, 4, desvio_inicio=70)


# ---------------------------------------------------------------- ajustes no editor (02/11/2026)

def test_spline_fixada_inclinacao_no_controle():
    # à mão: (0,0) e (2,0) com tangente horizontal, controle em (1,1): simetria -> s1 = 0
    assert pd.inclinacao_no_controle(0, 0, 0, 1, 1, 2, 0, 0) == pytest.approx(0)
    # reta y = x (s0 = s2 = 1) passando por (1,1): a spline é a própria reta, s1 = 1
    assert pd.inclinacao_no_controle(0, 0, 1, 1, 1, 2, 2, 1) == pytest.approx(1)
    # intervalos desiguais, conta à mão: h0 = 1, h1 = 3, d0 = 2, d1 = -2/3, s0 = s2 = 0
    # s1 = (3·(3·2 + 1·(-2/3)) - 0 - 0) / (2·4) = (3·16/3)/8 = 2
    assert pd.inclinacao_no_controle(0, 0, 0, 1, 2, 4, 0, 0) == pytest.approx(2)


def test_mover_camada_de_ancoragem():
    a = pd.arranjo_placas(19, 50, 4, 25)                 # 32,5 e 17,5, em pé
    # faixa da camada de cima: de 17,5 + 15 = 32,5 até 50 - 2 - 6,5 = 41,5
    assert pd.limites_camada(a, 50, 0) == (32.5, 41.5)
    assert pd.limites_camada(a, 50, 1) == (8.5, 17.5)
    m = pd.mover_camadas(a, 50, [36, None])
    assert m.camadas == [36, 17.5]
    assert sorted(z for z, o in m.placas if o == 36) == [5.5, 13.5]    # z das placas não muda
    with pytest.raises(ValueError):
        pd.mover_camadas(a, 50, [30, None])              # 12,5 < 15 entre eixos
    with pytest.raises(ValueError):
        pd.mover_camadas(a, 50, [42, None])              # placa a 1,5 cm da borda


def test_camada_movida_vai_para_as_secoes():
    medio = [(0, 25), (300, 5), (600, 25)]
    det = pd.detalhar(medio, 19, 50, 4, camadas_inicio=[38, 20])
    assert det.camadas[0].ordenada(0) == 38 and det.camadas[1].ordenada(40) == 20
    assert sorted({o for _, o in pd.secao_em(det, 0)}) == [20, 38]
    assert sorted({o for _, o in det.arranjo_inicio.placas}) == [20, 38]
    assert det.camadas[0].ordenada(600) == 32.5                        # a outra ponta não muda


