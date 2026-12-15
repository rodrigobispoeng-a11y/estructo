"""VI.11z10 (D-2334, 15/12/2026): a nervura de travamento da treliçada partida nos degraus do início dos blocos, como
o FOR0004M.GRE do TQS V26 (obra-padrão, Piso 2, L1; dados só no material privado).

No .GRE, na L1 (vigotas em x, face da V3 em x = 0,075): a coluna de blocos y = 0,40 começa em x = 0,325 (P1), as
colunas y = 4,18 e 4,60 em x = 0,10 (face do P6) e as outras em 0,075. O TQS tem duas transversais na faixa da coluna
y = 0,40, b = 0,025 em x = 0,0875 e b = 0,225 em x = 0,2125, e a de 0,025 corre também da vigota y = 3,97 até a face
do P6 (y = 4,0), onde apoia por G11: 0,107 tf no acidental que o Estructo mandava à V3.

Oráculo à mão (as quatro colunas acima; vigotas em y = 0,61, 1,03, 3,97, 4,39 e 4,81; blocos até x = 1,275):
- faixa da coluna y = 0,40: 0,075 a 0,325 (0,25 ≥ 0,05); a borda 0,10 dos blocos das colunas de 4,18 e 4,60 cai dentro
  dela → degraus [0,075; 0,10] e [0,10; 0,325];
- [0,075; 0,10] livre nas colunas 0,40, 4,18 e 4,60 (não na 0,82): c = 0,0875, b = 0,025, de 0,235 (sem vigota antes,
  a face da coluna) a 0,61 e de 3,97 a 4,81;
- [0,10; 0,325] só na coluna 0,40: c = 0,2125, b = 0,225, de 0,235 a 0,61;
- sem os degraus (D-1280): uma só, c = 0,20, b = 0,25, de 0,235 a 0,61.
"""
from types import SimpleNamespace

import pytest

from estructo.lajes import trelicada as tl

VIGOTAS = (0.61, 1.03, 3.97, 4.39, 4.81)


def _bloco(x0, x1, y0, y1):
    return SimpleNamespace(contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


CUBETAS = [_bloco(0.325, 1.275, 0.235, 0.565), _bloco(0.075, 1.275, 0.655, 0.985),
           _bloco(0.10, 1.275, 4.015, 4.345), _bloco(0.10, 1.275, 4.435, 4.765)]


def _arred(saida):
    return [(round(c, 6), round(b, 6), tuple(round(v, 6) for v in lim) if lim else None) for c, b, lim in saida]


def test_degraus_como_o_tqs():
    saida = tl.travamentos_dos_enchimentos(CUBETAS, "x", VIGOTAS, 0.05, degraus=True)
    assert _arred(saida) == [(0.0875, 0.025, (0.235, 0.61)), (0.0875, 0.025, (3.97, 4.81)),
                             (0.2125, 0.225, (0.235, 0.61))]


def test_sem_degraus_a_faixa_inteira():
    saida = tl.travamentos_dos_enchimentos(CUBETAS, "x", VIGOTAS, 0.05)
    assert _arred(saida) == [(0.2, 0.25, (0.235, 0.61))]


def test_degrau_estreito_so_dentro_de_faixa_com_a_folga():
    """Sem a coluna y = 0,40 (faixa de 0,25), a sobra de 0,025 das colunas do P6 não vira travamento (folga 0,05)."""
    assert tl.travamentos_dos_enchimentos(CUBETAS[1:], "x", VIGOTAS, 0.05, degraus=True) == []
    assert 0.325 - 0.075 == pytest.approx(0.25)
