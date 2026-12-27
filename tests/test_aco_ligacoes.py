"""MET.10: parafuso, furo, rasgamento e solda de filete. Oráculos: o relatório de um programa comercial de ligações pela NBR 8800:2024 (valores
impressos, com duas casas) e contas à mão."""
from __future__ import annotations

import pytest

from estructo.aco import ligacoes as lg

C68 = lg.classe("6.8")


@pytest.mark.parametrize("d, t, v", ((12, 37.70, 20.11), (16, 67.02, 35.74)))
def test_parafuso_do_relatorio(d, t, v):
    assert lg.tracao(0, d, C68).rd == pytest.approx(t, abs=0.005)
    assert lg.corte(0, d, C68).rd == pytest.approx(v, abs=0.005)


@pytest.mark.parametrize("ft, fv, d, soma", ((0.63, 11.25, 12, 0.31), (51.73, 1.55, 16, 0.5977), (57.03, 6.39, 16, 0.7559)))
def test_tracao_com_corte_do_relatorio(ft, fv, d, soma):
    assert lg.combinados(ft, fv, d, C68).sd == pytest.approx(soma, abs=0.004)


@pytest.mark.parametrize("lf, d, t, rd", ((33, 12, 10, 91.73), (31, 16, 10, 118.49), (17.1, 16, 12, 78.56), (32.1, 16, 12, 146.77), (26, 16, 12, 119.25)))
def test_contato_no_furo_do_relatorio(lf, d, t, rd):
    """lf impresso com uma casa: até 0,3 %."""
    assert lg.contato(1, lf, d, t, 430).rd == pytest.approx(rd, rel=0.0035)


def test_contato_limitado_pelo_diametro():
    """2,4·16·10·430/1,35 = 122,31 kN, por mais longe que esteja a borda."""
    assert lg.contato(1, 200, 16, 10, 430).rd == pytest.approx(122.311, abs=0.001)
    assert not lg.contato(1, -2, 16, 10, 430).ok


@pytest.mark.parametrize("compr, teta, rd", ((50, 89.6, 57.02), (50, 12.1, 39.84), (60, 89.4, 68.42)))
def test_filete_do_relatorio(compr, teta, rd):
    assert lg.filete(1, compr, 4, teta, 427.62).rd == pytest.approx(rd, abs=0.02)


def test_disposicao_dos_furos_do_relatorio():
    assert lg.espacamento_minimo(100, 16).rd == pytest.approx(43.2) and not lg.espacamento_minimo(40, 16).ok
    assert lg.espacamento_maximo(100, 12).rd == 288 and lg.espacamento_maximo(100, 5).rd == 120
    assert lg.borda_minima(16) == 22 and lg.borda_minima(12) == 19 and lg.borda_minima(40) == 50
    assert lg.distancia_maxima_a_borda(30, 12).rd == 144 and lg.distancia_maxima_a_borda(30, 15).rd == 150
    assert [lg.perna_minima(t) for t in (6, 7.1, 10.7, 16, 25)] == [3, 5, 5, 6, 8]


def test_rasgamento_a_mao():
    """Chapa de 10 mm, MR250: Agv = 2000, Anv = 1450, Ant = 300 mm². 0,6·400·1450 = 348 kN > 0,6·250·2000 = 300 kN → (300 + 120)/1,35 = 311,1."""
    assert lg.rasgamento_em_bloco(100, 2000, 1450, 300, 250, 400).rd == pytest.approx(311.11, abs=0.01)


def test_classe_fora_da_lista():
    with pytest.raises(ValueError, match="fora da lista"):
        lg.classe("9.9")
