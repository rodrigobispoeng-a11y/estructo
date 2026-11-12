"""P.6a2 (D-153): ferro com faixa de quantidade fixa, [início, fim, espaçamento, quantidade], na tabela, na gravação e
nas transformações."""
import pytest

from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf


def _ferro():
    # reta de 2 m, ø10; faixa de 1,2 m com 7 barras escritas C/20 (a conta daria teto(1,2/0,2) + 1 = 7 também; a fixa
    # muda para 9 para ver a diferença)
    return fdz.Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=10.0, marca=3, tipo="reto",
                     faixa=[(3.0, 0.0), (3.0, 1.2), 0.20, 9])


def test_quantidade_da_faixa_fixa_na_tabela():
    f = _ferro()
    assert fdz.validar_ferro(f) == [] and fdz.quantidade_total(f) == 9
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", escala=50, objetos=[dd.ObjetoDesenho(ferro=f)])
    (p,) = rf.posicoes(doc)
    assert (p.marca, p.quantidade, p.comprimento_cm, p.espacamento_cm) == (3, 9, 200, 20)
    textos = [t.texto for t in fdz.representacao(f, 50).textos]
    assert "9 N3 ø 10 C/20" in textos


def test_faixa_fixa_gravada_e_transformada():
    f = _ferro()
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", escala=50, objetos=[dd.ObjetoDesenho(ferro=f)])
    volta = dd.de_dict(dd.para_dict(doc))
    g = volta.objetos[0].ferro
    assert g.faixa[3] == 9 and fdz.quantidade_total(g) == 9 and dd.validar(volta) == []
    fdz.transformar(g, lambda p: (p[0] + 1.0, p[1]))
    assert g.faixa[0] == pytest.approx((4.0, 0.0)) and g.faixa[2:] == [0.20, 9]
    g.faixa = [(0, 0), (0, 1), 0.2, 0]
    assert any("faixa" in e for e in fdz.validar_ferro(g))
