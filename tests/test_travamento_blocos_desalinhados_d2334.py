"""Correção da D-2334 (24/12/2026): fileiras de blocos lançadas com pontas que diferem de micrômetros (a coordenada do
desenho importado) não abrem degrau nenhum. Na OBRA-2 as pontas diferiam de 4 a 26 µm e a laje do shaft ganhava, além das
três transversais do .GRE do TQS (larguras de 50, 100 e 50 cm), treze «faixas» de 4 a 434 µm. Duas delas, a 15 µm uma da
outra, caíam nos mesmos nós: barras duplicadas, e a grelha do pavimento inteiro não fechava o equilíbrio.

Oráculo à mão: as mesmas fileiras com as pontas exatas, em que a conta é direta. Três fileiras de blocos em x, com um vão
sem bloco de 2,0 a 4,0 m na do meio e de 2,5 a 3,5 m nas outras duas:
- os degraus do vão são [2,0; 2,5], [2,5; 3,5] e [3,5; 4,0], de larguras 0,5, 1,0 e 0,5 m e centros 2,25, 3,00 e 3,75;
- o do meio é livre nas três fileiras (limite None); os das pontas, só na do meio, entre as vigotas 0,50 e 1,00;
- as pontas de fora são todas iguais (0 e 6 m): não há degrau na ponta.
"""
import math
from types import SimpleNamespace

import pytest

from estructo.lajes import trelicada as tl

VIGOTAS = (0.50, 1.00)
ESPERADO = [(2.25, 0.5, (0.50, 1.00)), (3.0, 1.0, None), (3.75, 0.5, (0.50, 1.00))]
FILEIRAS = [((0.05, 0.45), (0.0, 2.5), (3.5, 6.0)), ((0.55, 0.95), (0.0, 2.0), (4.0, 6.0)),
            ((1.05, 1.45), (0.0, 2.5), (3.5, 6.0))]


def _blocos(erro, direcao):
    """Os blocos das fileiras, com a ponta de cada um deslocada de `erro`(fileira, ponta) em m."""
    saida = []
    for i, ((y0, y1), *vaos) in enumerate(FILEIRAS):
        for j, (x0, x1) in enumerate(vaos):
            x0, x1 = x0 + erro(i, 2 * j), x1 + erro(i, 2 * j + 1)
            pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            saida.append(SimpleNamespace(contorno=pts if direcao == "x" else [(y, x) for x, y in pts]))
    return saida


@pytest.mark.parametrize("direcao", ["x", "y"])
@pytest.mark.parametrize("micra", [0.0, 0.5, 3.71, 26.08, 200.0])
def test_ponta_com_erro_de_desenho_nao_abre_degrau(direcao, micra):
    erro = {0: 0.0, 1: 1.0, 2: -0.6}
    blocos = _blocos(lambda i, p: erro[(i + p) % 3] * micra * 1e-6, direcao)
    saida = tl.travamentos_dos_enchimentos(blocos, direcao, VIGOTAS, 0.05, degraus=True, pontas=True, ate_a_viga=True)
    assert len(saida) == len(ESPERADO), saida
    for (c, b, lim), (c0, b0, lim0) in zip(saida, ESPERADO):
        assert math.isclose(c, c0, abs_tol=2.1 * micra * 1e-6 + 1e-9) and math.isclose(b, b0, abs_tol=2.1 * micra * 1e-6 + 1e-9)
        assert lim == lim0


def test_degrau_de_verdade_continua():
    """O menor degrau medido no .GRE do TQS tem 2,5 cm (D-2359); um de 5 mm também segue sendo degrau."""
    blocos = _blocos(lambda i, p: 0.005 if (i, p) == (0, 0) else 0.0, "x")
    saida = tl.travamentos_dos_enchimentos(blocos, "x", VIGOTAS, 0.05, degraus=True, pontas=True, ate_a_viga=True)
    assert [(round(c, 6), round(b, 6), lim) for c, b, lim in saida] == [(0.0025, 0.005, (-math.inf, 0.50)), *ESPERADO]
