"""VN.1: calculadora de vento em edificações (D-4010). Oráculo: contas à mão com a NBR 6123:2023, passo a passo em cada teste."""
from dataclasses import replace

import pytest

from estructo.cargas import calculadora_vento as cv
from estructo.cargas import vento_outras_formas as vo
from estructo.cargas.vento_cobertura import ForaDaTabela


def caso(d, nome):
    return next(i for i in cv.calcular(d).incidencias if i.nome == nome)


def ce(incidencia, trecho):
    return next(z.ce for z in incidencia.zonas if trecho in z.nome)


def test_galpao_de_duas_aguas_a_mao():
    # 20 × 40 m, h = 6 m, 10°, V0 = 40, categoria II. Topo: 6 + 10·tg 10° = 7,763 m.
    # Vento a 90°: frontal de 40 m → classe B: S2 = 1,00·0,98·(0,7763)^0,09 = 0,9579; Vk = 38,32 m/s; q = 0,613·38,32² = 900 N/m²
    d = cv.DadosVento()
    i = caso(d, "Vento a 90°")
    assert (i.velocidade.classe, i.velocidade.s2) == ("B", pytest.approx(0.9579, abs=2e-4))
    assert i.velocidade.q == pytest.approx(0.900, abs=1e-3)
    # h/b = 0,3 e a/b = 2: Tabela 6 (A = +0,7; B = −0,5; C1 = −0,9) e Tabela 7 (−1,2 e −0,4)
    assert (ce(i, "barlavento"), ce(i, "sotavento"), ce(i, "Frente, de 0,0")) == (0.7, -0.5, -0.9)
    assert (ce(i, "Água esquerda"), ce(i, "Água direita")) == (-1.2, -0.4)
    # cpi de quatro faces permeáveis: 0 ou −0,3. Água de barlavento com cpi 0: −1,2·0,900 = −1,080 kN/m²
    assert i.cpis == (0.0, -0.3)
    agua = next(z for z in i.zonas if z.nome == "Água esquerda")
    assert i.pressao(agua, 0.0) == pytest.approx(-1.080, abs=2e-3)
    # arrancamento: 0,900·(1,2 + 0,4)·10·40 = 576 kN
    assert i.forcas[-1].valor == pytest.approx(576.0, abs=1.0)


def test_vento_ao_longo_vira_com_a_direcao():
    d = cv.DadosVento()
    ida, volta = caso(d, "Vento a 0°"), caso(d, "Vento a 180°")
    # faixas de b/3 ou a/4 (10 m), a/2 (20 m) e o resto, sempre da parede que recebe o vento
    assert [(z.caixa[0], z.caixa[1], z.ce) for z in ida.zonas if z.face == cv.TELHADO] == [(0, 10, -0.8), (10, 20, pytest.approx(-0.6)), (20, 40, pytest.approx(-0.2))]
    assert [(z.caixa[0], z.caixa[1]) for z in volta.zonas if z.face == cv.TELHADO] == [(30, 40), (20, 30), (0, 20)]
    # atrito (6.1.5): ℓ2/h = 6,7 > 4; h ≤ ℓ1: 0,04·q·(20 + 2·6)·(40 − 24) = 20,48·q
    assert next(f for f in ida.forcas if "Atrito" in f.nome).valor == pytest.approx(20.48 * ida.velocidade.q)


def test_uma_agua_troca_barlavento():
    d = cv.DadosVento(tipo=cv.UMA_AGUA)
    # Tabela 8, 10°: pelo lado alto −1,0 e −0,5; pelo baixo, a metade alta −0,4 e a baixa −1,0
    assert [ce(caso(d, "Vento a 90°"), n) for n in ("alta", "baixa")] == [-1.0, -0.5]
    assert [ce(caso(d, "Vento a 270°"), n) for n in ("alta", "baixa")] == [-0.4, -1.0]


def test_telhados_multiplos():
    # Tabela 10, 15°: média das linhas de 10° e 20° → a* = −0,9; z* = −0,45
    v = vo.multiplo_transversal(vo.SIMETRICO, 15.0, 4)
    assert len(v) == 8 and v[0] == pytest.approx(-0.9) and v[-1] == pytest.approx(-0.45)
    assert vo.multiplo_transversal(vo.SIMETRICO, 15.0, 4, volta=True) == v[::-1]
    assert vo.nomes_das_aguas(2) == ("a", "b", "x", "z")
    # Tabela 12, 30°, cinco tramos: a primeira m* vale −0,3 (nota a) e a outra +0,1; a 180° a última n* vale −0,5 (nota b)
    ida, volta = (vo.multiplo_transversal(vo.SERRA_VERTICAL, 30.0, 5, v) for v in (False, True))
    assert (ida[4], ida[6]) == (pytest.approx(-0.3), pytest.approx(0.1))
    assert (volta[5], volta[7]) == (pytest.approx(-0.1), pytest.approx(-0.5))
    assert vo.multiplo_transversal(vo.SERRA_60, 20.0, 3)[0] == 0.6
    with pytest.raises(ForaDaTabela):
        vo.multiplo_transversal(vo.SERRA_VERTICAL, 35.0, 3)
    with pytest.raises(ForaDaTabela, match="altura maior que o tramo"):
        cv.calcular(cv.DadosVento(tipo=cv.MULTIPLO, largura=5.0, altura=6.0))


def test_faixas_ao_longo_do_telhado_multiplo_e_atrito_do_shed():
    i = caso(cv.DadosVento(tipo=cv.MULTIPLO), "Vento a 0°")
    assert [(z.caixa[1], z.ce) for z in i.zonas if z.face == cv.TELHADO] == [(6, -0.8), (12, -0.6), (40, -0.2)]
    shed = cv.DadosVento(tipo=cv.SERRA_VERTICAL, inclinacao=20.0)
    # Tabela 12, nota 2: Ct = 0,1 a 0° da figura e 0,001·20 + 0,02 = 0,04 a 180°, sobre a planta de 60 × 40 m
    for nome, ct in (("Vento a 90°", 0.1), ("Vento a 270°", 0.04)):
        v = caso(shed, nome)
        assert next(f for f in v.forcas if "Atrito" in f.nome).valor == pytest.approx(ct * v.velocidade.q * 2400)


def test_cobertura_isolada_de_uma_agua():
    # Tabela 24, tg θ = 0,25: 1) 2,0 e 0,25; 2) 6 − 5 = 1,0 e 0,6 − 0,5 = 0,1, de sentido contrário
    assert vo.isolada_uma_agua(0.25, do_lado_alto=False) == ((2.0, 0.25), (-1.0, pytest.approx(-0.1)))
    assert vo.isolada_uma_agua(0.25, do_lado_alto=True)[0] == (-2.0, -0.25)
    assert len(vo.isolada_uma_agua(0.35, True)) == 1
    d = cv.DadosVento(tipo=cv.ISOLADA_UMA, largura=8.0, comprimento=20.0, altura=5.0)
    i = caso(d, "Vento a 90°, carregamento 1")                  # pelo lado alto, à esquerda: arranca e empurra para a direita
    vertical, horizontal, _ = (f.valor for f in i.forcas)
    media = (2.0 + 0.176327) / 2
    assert vertical == pytest.approx(-media * 160 * i.velocidade.q, rel=1e-5)
    assert horizontal == pytest.approx(media * 160 * 0.176327 * i.velocidade.q, rel=1e-5)
    assert caso(d, "Vento a 0°, atrito").forcas[0].valor == pytest.approx(0.05 * 160 * caso(d, "Vento a 0°, atrito").velocidade.q)


def test_cobertura_isolada_de_duas_aguas():
    # Tabela 25, tg θ = 0,2: 1) 2,4·0,2 + 0,6 = 1,08 e 3·0,2 − 0,5 = 0,10; 2) 0,12 − 0,74 = −0,62 e −1,0
    um, dois = vo.isolada_duas_aguas(0.2)
    assert um == (pytest.approx(1.08), pytest.approx(0.10)) and dois == (pytest.approx(-0.62), -1.0)
    # tg θ = 0,5: 1) 1,8 e 0,7; 2) 0,15 e −0,5. Com calha, o sinal troca
    assert vo.isolada_duas_aguas(0.5) == ((pytest.approx(1.8), 0.7), (pytest.approx(0.15), pytest.approx(-0.5)))
    assert vo.isolada_duas_aguas(0.5, calha=True)[0] == (pytest.approx(-1.8), -0.7)
    with pytest.raises(ForaDaTabela, match="altura livre"):
        cv.calcular(cv.DadosVento(tipo=cv.ISOLADA_DUAS, largura=20.0, altura=6.0))


def test_muro():
    # Tabela 23: ℓ/ha = 10 no solo: 1,2 a 90° e 1,5 a 50°, a 0,3·ℓ; afastado 0,125·ha, o meio entre o solo e o ar: 1,25 e 1,55
    assert vo.muro(20.0, 2.0) == ((90.0, pytest.approx(1.2), 10.0), (pytest.approx(50.0), pytest.approx(1.5), pytest.approx(6.0)))
    assert [c[1] for c in vo.muro(20.0, 2.0, 0.25)] == [pytest.approx(1.25), pytest.approx(1.55)]
    assert vo.muro(20.0, 2.0, 1.0, placas_nas_pontas=True) == ((90.0, 2.0, 10.0),)
    d = cv.DadosVento(tipo=cv.MURO, comprimento=20.0, altura=2.0)
    # classe A, z < 5 m: S2 = (0,5)^0,085 = 0,9428; q = 0,613·37,71² = 872 N/m²; F = 1,5·0,872·40 = 52,3 kN
    assert cv.calcular(d).incidencias[1].forcas[0].valor == pytest.approx(52.3, abs=0.1)


def test_pressao_interna():
    d = cv.DadosVento(aberturas=cv.DOMINANTE, face_dominante=cv.FRENTE, posicao_abertura=10.0, proporcao=2.5)
    assert caso(d, "Vento a 0°").cpis == (pytest.approx(0.55),)              # entre 2 (+0,5) e 3 (+0,6)
    assert caso(d, "Vento a 180°").cpis == (pytest.approx(-0.3),)            # Ce da parede de sotavento, a/b = 2
    assert caso(d, "Vento a 90°").cpis == (-0.9,)                            # face paralela, no trecho C1 (até b/2 = 10 m)
    perto = replace(d, posicao_abertura=2.0, proporcao=1.0)                  # a menos de 0,2·b = 4 m da aresta de barlavento
    assert caso(perto, "Vento a 90°").cpis == (pytest.approx(-0.7),)
    assert caso(perto, "Vento a 270°").cpis == (-0.5,)                       # do outro lado, longe da aresta
    oitoes = replace(d, aberturas=cv.OPOSTAS_FRENTE)
    assert (caso(oitoes, "Vento a 0°").cpis, caso(oitoes, "Vento a 90°").cpis) == ((0.2,), (-0.3,))
    with pytest.raises(ValueError, match="fora da face"):
        cv.calcular(replace(d, posicao_abertura=25.0))


def test_pressao_interna_pelas_areas():
    # 2 m² com +0,7 e 1 m² com −0,5: 4·(0,7 − c) = c + 0,5 → c = 0,46
    assert vo.cpi_pelas_areas([(2.0, 0.7), (1.0, -0.5)]) == pytest.approx(0.46)
    d = cv.DadosVento(aberturas=cv.AREAS, areas={cv.FRENTE: 2.0, cv.FUNDOS: 1.0, cv.ESQUERDA: 0.0, cv.DIREITA: 0.0, cv.TELHADO: 0.0})
    # a 0°: +0,7 e −0,3 → 4·(0,7 − c) = c + 0,3 → c = 0,5
    assert caso(d, "Vento a 0°").cpis[0] == pytest.approx(0.5)


def test_topografia():
    # 5.2 b), 10°, dt = 20 m, z = 10 m: 1 + (2,5 − 0,5)·tg 7° = 1,2456; a meia encosta, metade do acréscimo
    assert vo.s1_no_topo(10.0, 10.0, 20.0) == pytest.approx(1.2456, abs=1e-4)
    assert vo.s1_no_ponto(10.0, 10.0, 20.0, 40.0, morro=False) == pytest.approx(1.1228, abs=1e-4)
    assert vo.s1_no_ponto(10.0, 10.0, 20.0, 80.0, morro=False) == 1.0
    assert vo.s1_no_topo(10.0, 45.0, 20.0) == pytest.approx(1.62)
    # 31°, meio entre 17° (1 + 2·tg 14° = 1,4987) e 45° (1,62)
    assert vo.s1_no_topo(10.0, 31.0, 20.0) == pytest.approx(1.5593, abs=1e-4)
    # no talude, a pior cota pode ser o chão: S1 a z = 0 vale 1 + 2,5·tg 7° = 1,307, com o S2 de 5 m
    v = cv.velocidade(cv.DadosVento(relevo=cv.TALUDE, desnivel=5.0), 20.0)
    assert (v.z, v.s1) == (0.0, pytest.approx(1.307, abs=1e-3))


def test_vedacao_usa_a_classe_a():
    r = cv.calcular(cv.DadosVento())
    # S2 classe A no topo: 0,7763^0,085 = 0,9787; q = 0,613·39,15² = 939 N/m². Junto aos oitões: (−1,4 − 0)·0,939 = −1,315
    assert r.vedacao.q == pytest.approx(0.939, abs=1e-3)
    assert next(l for l in r.locais if l.nome == "Telhado, junto aos oitões").pressao == pytest.approx(-1.315, abs=2e-3)
    # cumeeira na menor dimensão (D-3983): os oitões valem em toda a borda
    invertido = cv.calcular(cv.DadosVento(comprimento=15.0, largura=20.0))
    assert [l.cpe for l in invertido.locais if l.nome.startswith("Telhado, ") and "fora" not in l.nome] == [-1.4, -1.4, -1.4, -1.2]
    assert cv.calcular(cv.DadosVento(reduz_vedacao=True)).vedacao.q == pytest.approx(0.939 * 0.92 ** 2, abs=1e-3)


@pytest.mark.parametrize("tipo", cv.TIPOS)
def test_todo_tipo_calcula(tipo):
    d = cv.DadosVento(tipo=tipo, largura=12.0, flecha=2.0)
    r = cv.calcular(d)
    assert r.incidencias and all(i.forcas and i.velocidade.q > 0 for i in r.incidencias)


def test_bordas_do_telhado_multiplo():
    # Tabela 12: na faixa y da frente e dos fundos, −2,0 no primeiro e no último tramo e −1,5 nos do meio. cpi maior: 0.
    # q classe A no topo, 6 + 10·tg 30° = 11,77 m: S2 = 1,1774^0,085·1,00 = 1,0140; q = 0,613·40,56² = 1,0085 kN/m²
    d = cv.DadosVento(tipo=cv.SERRA_VERTICAL, largura=10.0, tramos=4, inclinacao=30.0)
    p = {l.nome: l.pressao for l in cv.calcular(d).locais}
    assert p["Telhado, frente e fundos no primeiro e no último tramo"] == pytest.approx(-2.017, abs=2e-3)
    assert p["Telhado, frente e fundos nos tramos do meio"] == pytest.approx(-1.513, abs=2e-3)
    assert p["Telhado, cumeeiras até h de cada ponta"] == pytest.approx(-2.017, abs=2e-3)
    assert p["Telhado, cumeeiras no meio"] == pytest.approx(-1.513, abs=2e-3)
    assert not any("tramos do meio" in l.nome for l in cv.calcular(replace(d, tramos=2)).locais)


def test_pressao_interna_pelas_faces_do_shed():
    # Tabela 12, 30°, quatro tramos, só as faces verticais abertas: a 90°, (0,7 − 0,6 − 0,3 + 0,1)/4 = −0,025; a 270°, −(0,2 + 0,1 + 0,2 + 0,6)/4
    so_a_serra = {**dict.fromkeys((*cv.FACES, cv.TELHADO), 0.0), cv.FACES_DA_SERRA: 5.0}
    d = cv.DadosVento(tipo=cv.SERRA_VERTICAL, largura=10.0, tramos=4, inclinacao=30.0, aberturas=cv.AREAS, areas=so_a_serra)
    for nome, esperado in (("Vento a 90°", (0.7 - 0.6 - 0.3 + 0.1) / 4), ("Vento a 270°", -0.275)):
        i = caso(d, nome)
        verticais = [z.ce for z in i.zonas if "face vertical" in z.nome]
        assert sum(verticais) / 4 == pytest.approx(esperado) and i.cpis[0] == pytest.approx(esperado)
    # ao longo das cumeeiras, as faixas do telhado pelo comprimento: 6 m, 6 m e 28 m. A 30°: (6·0,9 + 6·0,6 + 28·0,3)/40 = 0,435
    assert caso(d, "Vento a 0°").cpis[0] == pytest.approx(-0.435)


def test_telhas_fora_das_bordas():
    p = {l.nome: (l.cpe, l.cpi, l.pressao) for l in cv.calcular(cv.DadosVento()).locais}
    # parede a barlavento com cpi −0,3: (0,7 + 0,3)·0,939 = +0,939. Uma água a 30°: a borda baixa não fica abaixo do Ce de −0,8
    assert p["Paredes, fora das bordas, pressão"] == (0.7, -0.3, pytest.approx(0.939, abs=1e-3))
    uma = cv.calcular(cv.DadosVento(tipo=cv.UMA_AGUA, inclinacao=30.0)).locais
    assert max(l.cpe - l.cpi for l in uma if "beirais" in l.nome) <= -0.8


# --- VN.3 -------------------------------------------------------------------------------------------------------------
def test_calha_central_a_mao():
    # Tabela 9, h/b = 0,5, a/b = 1,5 (meio entre 1 e 2) e sem platibanda: a 90°, (−0,6 − 0,8)/2 = −0,7 e (−0,2 − 0,3)/2 = −0,25;
    # a 0°, (−0,7 − 0,4)/2 = −0,55 e (−0,1 + 0,2)/2 = +0,05
    d = cv.DadosVento(tipo=cv.CALHA, comprimento=30.0, largura=20.0, altura=10.0)
    i = caso(d, "Vento a 90°")
    assert (ce(i, "Água esquerda"), ce(i, "Água direita")) == (pytest.approx(-0.7), pytest.approx(-0.25))
    i = caso(d, "Vento a 270°")
    assert (ce(i, "Água esquerda"), ce(i, "Água direita")) == (pytest.approx(-0.25), pytest.approx(-0.7))
    assert [z.ce for z in caso(d, "Vento a 0°").zonas if z.face == cv.TELHADO] == [pytest.approx(-0.55), pytest.approx(0.05)]
    # platibanda de 0,075·h: meio entre as linhas de 0,05 e de 0,1; com a/b = 1: (−0,65; −0,3; −0,7; −0,2)
    assert vo.calha_central(12.0, 20.0, 20.0, 10.0, 0.75) == pytest.approx((-0.65, -0.3, -0.7, -0.2))
    assert vo.calha_central(12.0, 20.0, 20.0, 10.0, 1.5) == pytest.approx((-0.7, -0.4, -0.7, -0.3))
    for errado in (dict(altura=11.0), dict(inclinacao=20.0), dict(platibanda=2.5), dict(comprimento=15.0)):
        with pytest.raises(ForaDaTabela):
            cv.calcular(replace(d, **errado))


def test_arco_a_mao():
    # vão de 20 m, flecha de 4 m (1/5), h = 5 m (h/ℓ2 = 0,25): Tabela 15: −0,9 −0,6 −0,8 −0,8 −0,4 −0,2
    d = cv.DadosVento(tipo=cv.ARCO, largura=20.0, flecha=4.0, altura=5.0, comprimento=40.0)
    i, volta = caso(d, "Vento a 90°"), caso(d, "Vento a 270°")
    ces = [z.ce for z in i.zonas if z.face == cv.TELHADO]
    assert ces == pytest.approx([-0.9, -0.6, -0.8, -0.8, -0.4, -0.2])
    assert [z.ce for z in volta.zonas if z.face == cv.TELHADO] == pytest.approx(ces[::-1])
    # raio (10² + 4²)/8 = 14,5 m; meio ângulo asen(10/14,5) = 43,603°; as divisas a 14,534° e 29,069°: y = 10 ± 3,639 e 10 ± 7,045
    assert vo.raio_do_arco(20.0, 4.0) == pytest.approx(14.5)
    assert cv.divisas(d) == pytest.approx([0.0, 2.955, 6.361, 10.0, 13.639, 17.045, 20.0], abs=2e-3)
    # arrancamento com cpi 0: 40·q·[2,955·(0,9 + 0,2) + 3,406·(0,6 + 0,4) + 3,639·(0,8 + 0,8)] = 40·q·12,479
    assert i.forcas[-1].valor == pytest.approx(499.2 * i.velocidade.q, rel=1e-3)
    # segmento circular: 14,5²·(0,76101 − sen·cos = 0,49941) = 55,00 m²
    assert vo.area_do_arco(20.0, 4.0) == pytest.approx(55.0, abs=0.05)
    # Tabela 16: quartos de 10 m
    assert [(z.caixa[1], z.ce) for z in caso(d, "Vento a 0°").zonas if z.face == cv.TELHADO] == [(10, -0.8), (20, -0.6), (30, -0.3), (40, -0.2)]
    with pytest.raises(ForaDaTabela):
        cv.calcular(replace(d, flecha=5.0))


def test_arco_abatido_nunca_fica_abaixo_do_telhado_plano():
    # flecha de 1/20 do vão, 20 × 40, h = 5: telhado plano da Tabela 7 ao longo: −0,8 até 10 m, −0,4 até 20 m e −0,2; o arco manda em −0,6 e −0,3
    faixas = vo.arco_longitudinal(20.0, 1.0, 40.0, 5.0)
    assert faixas == ((10.0, -0.8), (20.0, -0.6), (30.0, -0.3), (40.0, -0.2))
    r = cv.calcular(cv.DadosVento(tipo=cv.ARCO, largura=20.0, flecha=1.0, altura=5.0))
    assert any("1/10" in a for a in r.avisos) and min(l.cpe for l in r.locais if l.nome.startswith("Telhado")) == -2.0


def test_arco_abatido_mais_curto_que_o_vao_e_semicirculo():
    # vão 20, comprimento 12, h = 8: h/b = 0,667 na Tabela 7, com −0,6 a sotavento no telhado plano
    d = cv.DadosVento(tipo=cv.ARCO, largura=20.0, comprimento=12.0, altura=8.0, flecha=1.0)
    assert [z.ce for z in caso(d, "Vento a 90°").zonas if z.face == cv.TELHADO][3:] == pytest.approx([-0.6] * 3)
    # flecha de meio vão, em que o arredondamento passava de seno 1: área de meio círculo
    assert vo.divisas_do_arco(12.9, 6.45)[3] == pytest.approx((6.45, 6.45))
    assert vo.area_do_arco(12.9, 6.45) == pytest.approx(3.14159265 * 6.45 ** 2 / 2, rel=1e-6)
