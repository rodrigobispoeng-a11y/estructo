"""Ajustes da P.7 (pedidos do Eng. Rodrigo, 15/11/2026): a chamada do ferro numa posição dada, em duas linhas, e a faixa
que conta mas não se desenha (o grampo do pilar na faixa do estribo, como na prancha 011 do escritório).

Oráculo à mão: estribo N2 ø 5 com faixa de 0 a 2,88 m e s = 12 cm → ⌊2,88 / 0,12⌋ + 1 = 25 barras; a chamada no
formato do escritório «25 N2 ø 5 C/12 C=133» parte antes de « C/» em «25 N2 ø 5» e «C/12 C=133». Em 1:50, o texto
corrente de h mm de papel desce h × 0,05 m: a primeira linha fica em y = 1,0 − 0,05 h e a segunda em
y = 1,0 − 0,05 × 2,6 h (uma altura e 0,6 de entrelinha a mais).
"""
import pytest

from estructo.desenho import ferro_desenho as fd


def _estribo(**kw):
    pts = [(0.0, 0.0), (0.28, 0.0), (0.28, 0.88), (0.0, 0.88)]
    return fd.Ferro(pontos=pts, bitola=5.0, aco="60A", uso="estribo", marca=2, tipo="generico", comprimento_cm=133,
                    faixa=[(5.0, 0.0), (5.0, 2.88), 0.12], **kw)


def test_chamada_em_duas_linhas_no_ponto_dado():
    f = _estribo(chamada=[0.14, 1.0])
    assert fd.validar_ferro(f) == []
    rep = fd.representacao(f, 50, fd.FORMATO_ESCRITORIO)
    h = fd._altura("texto.corrente")
    linhas = [t for t in rep.textos if t.angulo == 0.0 and t.pontos[0][0] == pytest.approx(0.14)]
    assert [t.texto for t in linhas] == ["25 N2 ø 5", "C/12 C=133"]
    assert linhas[0].pontos[0][1] == pytest.approx(1.0 - 0.05 * h)
    assert linhas[1].pontos[0][1] == pytest.approx(1.0 - 0.05 * 2.6 * h)
    fd.transformar(f, lambda p: (p[0] + 1.0, p[1] - 2.0))
    assert f.chamada == pytest.approx([1.14, -1.0])


def test_faixa_que_conta_mas_nao_se_desenha():
    f = _estribo(faixa_desenhada=False)
    rep = fd.representacao(f, 50, fd.FORMATO_ESCRITORIO)
    assert rep.faixa == [] and fd.quantidade_total(f) == 25
    assert fd.texto_chamada(f, formato=fd.FORMATO_ESCRITORIO) == "25 N2 ø 5 C/12 C=133"
    assert len(fd.representacao(_estribo(), 50, fd.FORMATO_ESCRITORIO).faixa) == 3     # linha e os dois marcadores
