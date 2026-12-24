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


@pytest.mark.parametrize("degraus", [True, False])
def test_faixa_com_a_folga_minima_nao_some(degraus):
    """Faixa de 5 cm (a folga mínima) entre 2,00 e 2,05: o bloco da fileira do meio começa 15 µm antes. Continua uma transversal
    só, de 5 cm, no centro 2,025, em todas as fileiras."""
    def fileira(y0, x):
        return [SimpleNamespace(contorno=[(a, y0), (b, y0), (b, y0 + 0.4), (a, y0 + 0.4)]) for a, b in ((0.0, 2.0), (x, 4.0))]
    blocos = [*fileira(0.05, 2.05), *fileira(0.55, 2.05 - 15e-6), *fileira(1.05, 2.05)]
    saida = tl.travamentos_dos_enchimentos(blocos, "x", VIGOTAS, 0.05, degraus=degraus, pontas=True, ate_a_viga=True)
    assert [(round(c, 4), round(b, 4), lim) for c, b, lim in saida] == [(2.025, 0.05, None)]


def test_nervura_da_calha_encostada_nao_tira_a_transversal_do_macico():
    """Nervura da calha de 2,6 a 2,7 m (centro 2,65), encostada na transversal do maciço, de 2,4 a 2,6 (centro 2,50): com a
    nervura 15 µm antes, continuam as duas; sobreposta de 5 cm, a do maciço sai (D-2544)."""
    def restam(c):
        m = [{"transversais": [(2.5, 0.2, (0.5, 1.0))]}]
        return tl.nervuras_da_calha([(c, 0.1, None)], m, (), "x", 0.1)[1], m[0]["limite"]
    assert restam(2.65 - 15e-6) == ([(2.5, 0.2, (0.5, 1.0))], (2.5, 2.5))
    assert restam(2.60) == ([], (2.60, 2.60))


def test_nervura_da_calha_encostada_na_do_shaft_segue_inteira():
    """A nervura do shaft vai de 2,7 a 2,8 m e a da calha de 2,6 a 2,7: só se encostam, com 15 µm de erro."""
    shaft = [[(2.7 - 15e-6, 0.5), (2.8, 0.5), (2.8, 1.0), (2.7 - 15e-6, 1.0)]]
    assert tl.nervuras_da_calha([(2.65, 0.1, None)], [], shaft, "x", 0.1, VIGOTAS)[0] == [(2.65, 0.1, None)]
