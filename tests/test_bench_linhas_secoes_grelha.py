"""VI.11e3h: o comparador da malha da laje junta os trechos de mesma seção e acha a linha que só um lado tem."""
from tools.bench.linhas_secoes_grelha_tqs import comparar, iguais, trechos


def test_trechos_juntam_so_a_mesma_secao_e_param_no_furo():
    barras = [((0, 1), (1, 1), "A"), ((2, 1), (1, 1), "A"), ((2, 1), (3, 1), "B"), ((4, 1), (5, 1), "B"),
              ((0.5, 0), (0.5, 2), "C"), ((0, 0), (1, 1), "inclinada")]
    assert trechos(barras) == {("x", 1): [[0, 2, "A"], [2, 3, "B"], [4, 5, "B"]], ("y", 0.5): [[0, 2, "C"]]}


def test_comparar_casa_linhas_proximas_e_mostra_as_sobras():
    tqs = {("x", 1.0): [[0, 2, "A"]], ("y", 0.5): [[0, 2, "C"]]}
    estructo = {("x", 1.003): [[0.002, 2, "A"]], ("x", 3.0): [[0, 1, "D"]]}
    saida = comparar(tqs, estructo)
    assert saida == [(("x", 1.0), [[0, 2, "A"]], [[0.002, 2, "A"]]), (("x", 3.0), [], [[0, 1, "D"]]),
                     (("y", 0.5), [[0, 2, "C"]], [])]
    assert [iguais(t, e) for _k, t, e in saida] == [True, False, False]
    assert not iguais([[0, 2, "A"]], [[0, 2, "B"]])
