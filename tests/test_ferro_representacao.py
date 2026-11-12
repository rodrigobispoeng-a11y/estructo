"""P.3d2: representação do ferro no desenho: eixo com as dobras no raio do pino (retas e arcos), faixa com marcadores
e texto, chamada. Oráculos à mão em cada teste."""
import math

import pytest

from estructo.desenho import barra as br
from estructo.desenho import ferro_desenho as fd


def _comprimento(prims):
    total = 0.0
    for p in prims:
        if p.tipo == "Linha":
            total += math.dist(*p.pontos)
        elif p.tipo == "Arco":
            total += abs(p.raio * p.varredura)
    return total


def test_eixo_em_l_com_arco():
    # ø10 CA-50, r = 0,03: reta (0,0)-(0,97;0), arco de centro (0,97; 0,03) de −90° a 0°, reta (1; 0,03)-(1; 0,5)
    f = fd.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0), (1.0, 0.5)], bitola=10.0)
    prims = fd.eixo_desenhado(f)
    assert [p.tipo for p in prims] == ["Linha", "Arco", "Linha"]
    assert prims[0].pontos[1] == pytest.approx((0.97, 0.0))
    arco = prims[1]
    assert arco.pontos[0] == pytest.approx((0.97, 0.03)) and arco.raio == pytest.approx(0.03)
    assert math.degrees(arco.inicio) % 360 == pytest.approx(270.0) and math.degrees(arco.varredura) == pytest.approx(90.0)
    assert prims[2].pontos[0] == pytest.approx((1.0, 0.03))
    # o desenho tem o comprimento do eixo da P.3a: 1,5 − 0,06 + 0,03·π/2
    assert _comprimento(prims) == pytest.approx(br.comprimento(fd.barra_de(f), "eixo"), abs=1e-12)


def test_dobra_a_direita_e_estribo_fechado():
    # volta para a direita: (0,0)-(1,0)-(1,−0,5); arco anti-horário de 90° a 180°, centro (0,97; −0,03)
    f = fd.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0), (1.0, -0.5)], bitola=10.0)
    arco = fd.eixo_desenhado(f)[1]
    assert arco.pontos[0] == pytest.approx((0.97, -0.03))
    assert math.degrees(arco.inicio) == pytest.approx(0.0) and math.degrees(arco.varredura) == pytest.approx(90.0)
    e = fd.Ferro(pontos=[(0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)], bitola=5.0, aco="60A", uso="estribo", fechada=True)
    prims = fd.eixo_desenhado(e)
    assert sum(p.tipo == "Arco" for p in prims) == 4 and sum(p.tipo == "Linha" for p in prims) == 4
    assert _comprimento(prims) == pytest.approx(1.4 - 4 * 0.02 + 4 * 0.01 * math.pi / 2, abs=1e-12)


def test_trecho_reto_sem_dobra_nao_vira_arco():
    f = fd.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)], bitola=10.0)
    prims = fd.eixo_desenhado(f)
    assert [p.tipo for p in prims] == ["Linha", "Linha"]


def test_faixa_e_textos():
    # estribo com faixa de 1,44 m c/18 a 1:50: marcadores de raio 0,75 mm de papel = 0,0375 m nas pontas; texto da
    # faixa "9 N3 ø 5 C/18" no meio da faixa, 1,7 mm (0,085 m) de altura; chamada "N3 ø 5 C=142" de 2,0 mm (0,1 m)
    e = fd.Ferro(pontos=[(0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)], bitola=5.0, aco="60A", uso="estribo", fechada=True,
                 marca=3, faixa=[(1.0, 0.0), (1.0, 1.44), 0.18])
    rep = fd.representacao(e, 50)
    circulos = [p for p in rep.faixa if p.tipo == "Círculo"]
    assert len(circulos) == 2 and circulos[0].raio == pytest.approx(0.0375)
    assert {tuple(c.pontos[0]) for c in circulos} == {(1.0, 0.0), (1.0, 1.44)}
    textos = {t.texto: t for t in rep.textos}
    assert set(textos) == {"9 N3 ø 5 C/18", "N3 ø 5 C=142"}
    tf = textos["9 N3 ø 5 C/18"]
    assert tf.altura_texto == pytest.approx(1.7) and tf.fonte == "Romans"
    assert math.degrees(tf.angulo) == pytest.approx(90.0)        # ao longo da faixa vertical
    assert textos["N3 ø 5 C=142"].altura_texto == pytest.approx(2.0)


def test_chamada_sem_faixa_com_quantidade():
    # 2 barras em L ø10: "2 N1 ø 10 C=151" no trecho reto mais longo do desenho, a reta de 0 a 0,97 m antes do arco
    # (meio x = 0,485), do lado de fora: o centro dos vértices (0,667; 0,167) está acima, então o texto vai abaixo,
    # com a base a 1 mm + 2 mm de altura de papel da reta (0,15 m a 1:50)
    f = fd.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0), (1.0, 0.5)], bitola=10.0, quantidade=2)
    rep = fd.representacao(f, 50)
    assert rep.faixa == []
    (t,) = rep.textos
    assert t.texto == "2 N1 ø 10 C=151"
    assert t.angulo == pytest.approx(0.0)
    assert t.pontos[0] == pytest.approx((0.485, -0.15))
    # barra reta sem gancho: acima, a 1 mm (0,05 m)
    (r,) = fd.representacao(fd.Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=10.0), 50).textos
    assert r.pontos[0] == pytest.approx((1.0, 0.05))


def test_chamada_do_estribo_fora_dele():
    # estribo 20×50 no eixo (0..0,2 × 0..0,5): o trecho mais longo é vertical; a chamada fica fora (x < 0 ou x > 0,2)
    e = fd.Ferro(pontos=[(0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)], bitola=5.0, aco="60A", uso="estribo", fechada=True)
    (t,) = fd.representacao(e, 50).textos
    assert t.pontos[0][0] < 0.0 or t.pontos[0][0] > 0.2


def test_trecho_curto_nao_desenha_reta_invertida():
    # ø10: tangente de 0,03 em cada dobra de 90°; o trecho do meio de 0,04 < 0,06 fica sem reta
    f = fd.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0), (1.0, 0.04), (2.0, 0.04)], bitola=10.0)
    assert [p.tipo for p in fd.eixo_desenhado(f)] == ["Linha", "Arco", "Arco", "Linha"]


def test_chamada_arredonda_meio_centimetro_para_cima():
    # reta de 1,505 m: 150,5 cm → C=151 (o round do Python daria 150)
    assert fd.texto_chamada(fd.Ferro(pontos=[(0.0, 0.0), (1.505, 0.0)], bitola=10.0)).endswith("C=151")
