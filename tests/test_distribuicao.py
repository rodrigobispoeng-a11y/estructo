"""P.3c: faixas de distribuição, trechos de espaçamento variável, ferro corrido (com emendas) e ferro variável.
Oráculos à mão em cada teste. Regra da quantidade (D-141): barras nas duas pontas e espaçamento real menor ou igual ao
nominal, n = teto(L/s) + 1."""
import pytest

from estructo.desenho import distribuicao as ds


def test_quantidade():
    assert ds.quantidade(1.44, 0.18) == 9           # 1,44/0,18 = 8 exato → 9 barras ("9 N5 c/18")
    assert ds.quantidade(1.50, 0.18) == 10          # 8,33 → 9 vãos → 10 barras, espaçamento real 0,1667
    assert ds.quantidade(0.0, 0.18) == 1
    assert ds.quantidade(1.44 + 1e-12, 0.18) == 9   # ruído de ponto flutuante não cria barra
    with pytest.raises(ValueError):
        ds.quantidade(1.0, 0.0)
    with pytest.raises(ValueError):
        ds.quantidade(-1.0, 0.1)


def test_faixa_posicoes():
    f = ds.Faixa(inicio=(0.0, 0.0), fim=(0.0, 1.5), espacamento=0.18)
    assert f.comprimento == pytest.approx(1.5)
    assert f.quantidade == 10
    assert f.espacamento_real == pytest.approx(1.5 / 9)
    ps = f.posicoes()
    assert len(ps) == 10 and ps[0] == pytest.approx((0.0, 0.0)) and ps[-1] == pytest.approx((0.0, 1.5))
    assert ps[1][1] == pytest.approx(1.5 / 9)
    assert ds.texto_faixa(f, marca=5, bitola=5.0) == "10 N5 ø 5 C/18"   # espaçamento nominal, cm
    g = ds.Faixa(inicio=(0.0, 0.0), fim=(0.0, 1.0), espacamento=0.125)
    assert ds.texto_faixa(g, marca=2, bitola=6.3) == "9 N2 ø 6.3 C/12.5"


def test_faixa_inclinada_e_ponto():
    f = ds.Faixa(inicio=(1.0, 1.0), fim=(4.0, 5.0), espacamento=1.0)   # L = 5 → 6 barras
    assert f.quantidade == 6
    assert f.posicoes()[1] == pytest.approx((1.6, 1.8))
    um = ds.Faixa(inicio=(2.0, 2.0), fim=(2.0, 2.0), espacamento=0.1)
    assert um.quantidade == 1 and um.posicoes() == [(2.0, 2.0)]
    neg = ds.Faixa(inicio=(-1.0, 0.0), fim=(1.0, 0.0), espacamento=0.5)
    assert neg.quantidade == 5
    for ruim in [dict(inicio=(0, float("nan")), fim=(1, 0), espacamento=0.1),
                 dict(inicio=(0, 0, 0), fim=(1, 0), espacamento=0.1),
                 dict(inicio=(0, 0), fim=(1, 0), espacamento=0.0)]:
        with pytest.raises(ValueError):
            ds.Faixa(**ruim)


def test_trechos_variaveis():
    # viga de 3,00 m: 0,60 a c/10, 1,80 a c/20, 0,60 a c/10. Trechos: 7 + 10 + 7 barras, menos as 2 das divisas
    # repetidas = 22; abscissas: 0..0,6 de 0,1 em 0,1; 0,8..2,4 de 0,2 em 0,2; 2,5..3,0 de 0,1 em 0,1
    xs = ds.abscissas_variaveis([(0.6, 0.10), (1.8, 0.20), (0.6, 0.10)])
    assert len(xs) == 22
    esperado = [k * 0.1 for k in range(7)] + [0.6 + k * 0.2 for k in range(1, 10)] + [2.4 + k * 0.1 for k in range(1, 7)]
    assert xs == pytest.approx(esperado)
    with pytest.raises(ValueError):
        ds.abscissas_variaveis([])
    with pytest.raises(ValueError):
        ds.abscissas_variaveis([(1.0, -0.1)])


def test_corrido():
    # 30 m com barras de 12 m e emenda de 0,50 m: cada peça além da primeira avança 11,5 m; 12 + 11,5 = 23,5 < 30 →
    # 3 peças; total de aço = 30 + 2·0,5 = 31,0 m; peças 12, 12 e 30 − 23,5 + 0,5 = 7,0 m
    c = ds.corrido(30.0, emenda=0.5, comercial=12.0)
    assert c.pecas == pytest.approx([12.0, 12.0, 7.0])
    assert c.total == pytest.approx(31.0)
    assert ds.corrido(10.0, emenda=0.5).pecas == pytest.approx([10.0])          # cabe numa barra: sem emenda
    assert ds.corrido(12.0, emenda=0.5).pecas == pytest.approx([12.0])
    with pytest.raises(ValueError):
        ds.corrido(30.0, emenda=12.0, comercial=12.0)                            # emenda não deixa avançar


def test_variavel():
    # 5 barras de 2,00 a 3,00 m: 2,00; 2,25; 2,50; 2,75; 3,00 → total 12,50, médio 2,50
    v = ds.variavel(2.0, 3.0, 5)
    assert v.comprimentos == pytest.approx([2.0, 2.25, 2.5, 2.75, 3.0])
    assert v.total == pytest.approx(12.5) and v.medio == pytest.approx(2.5)
    assert ds.variavel(2.0, 2.0, 1).comprimentos == pytest.approx([2.0])
    with pytest.raises(ValueError):
        ds.variavel(2.0, 3.0, 1)
    with pytest.raises(ValueError):
        ds.variavel(2.0, 3.0, 0)


def test_faixa_com_quantidade_fixa():
    # P.6a2 (D-153): a aplicação dá a quantidade (23 barras em 2,6 m, espaçamento escrito 13 cm): a faixa não recalcula
    # teto(2,6/0,13) + 1 = 21; o espaçamento real é 2,6/22 = 0,11818 m
    f = ds.Faixa((0.0, 0.0), (0.0, 2.6), 0.13, quantidade_fixa=23)
    assert f.quantidade == 23 and f.espacamento_real == pytest.approx(2.6 / 22)
    assert len(f.posicoes()) == 23 and f.posicoes()[-1] == pytest.approx((0.0, 2.6))
    assert ds.texto_faixa(f, 1, 12.5) == "23 N1 ø 12.5 C/13"
    assert ds.Faixa((0.0, 0.0), (0.0, 2.6), 0.13).quantidade == 21
    assert ds.Faixa((1.0, 1.0), (1.0, 1.0), 0.13, quantidade_fixa=1).posicoes() == [(1.0, 1.0)]
    for q in (0, -2, 2.0, True):
        with pytest.raises(ValueError):
            ds.Faixa((0.0, 0.0), (0.0, 2.6), 0.13, quantidade_fixa=q)
    with pytest.raises(ValueError):                       # uma barra só não ocupa uma faixa com comprimento
        ds.Faixa((0.0, 0.0), (0.0, 2.6), 0.13, quantidade_fixa=1)
