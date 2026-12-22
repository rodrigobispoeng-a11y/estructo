"""VI.11z31 (D-2359, 19/12/2026): o degrau da ponta da coluna de blocos mais curta vira nervura de travamento, e na coluna
da ponta sem vigota o degrau segue até a viga, como o FOR0004M.GRE do TQS V26 (obra-padrão, Piso 2, L1; dados só no
material privado; critérios `grelha_trelicada_travamento_degrau_ponta`, padrão 1, e
`grelha_trelicada_travamento_ate_a_viga`, padrão 1 desde a D-2360; antes 0: ligado, o placar 60 tirava 3 momentos
pequenos do P1 da meta, compensados pela ponta da faixa de borda com I/20).

No .GRE, L1 (vigotas em x, faces das vigas em x = 0,075 e 4,925; y = 0,075 a face da V1): a coluna de blocos
y = 4,60 termina em x = 4,85 (face do P7), as outras em 4,875. O TQS põe a barra x = 4,8625 (b = 0,025, h = 0,13) da
vigota y = 4,39 à face do P7; o Estructo só tinha a transversal de borda x = 4,90 (4,875 a 4,925). No canto do P1, as
transversais x = 0,0875 e 0,2125 da coluna y = 0,40 (a primeira, sem vigota antes) começam em y = 0,075, na face da
V1, com nós em 0,085 e 0,155 da faixa de borda; o Estructo as começava na face dos blocos (0,235). Cargas de barra de
laje ≠ .GRE no Piso 2: 24 → 15.

Oráculo à mão (as colunas do test_travamento_degraus_d2334 e as mesmas terminando em 4,875, menos a y = 4,60, que
termina em 4,85; vigotas em y = 0,61, 1,03, 3,97, 4,39 e 4,81):
- a0 = 0,075 e a1 = 4,875 (os extremos dos blocos);
- na ponta a1, só a coluna y = 4,60 tem sobra: [4,85; 4,875], 0,025 < folga 0,05 → com o critério, c = 4,8625,
  b = 0,025, livre só na coluna 4,60 (entre as vigotas 4,39 e 4,81) → (4,39; 4,81);
- na ponta a0, [0,075; 0,10] e [0,10; 0,325] já são degraus da faixa da coluna 0,40 (D-2334); a coluna 0,40 é a
  primeira e não tem vigota antes: o limite de baixo vai até a viga (−∞, cortado pela face na grelha) em vez de 0,235.
"""
import math
from types import SimpleNamespace

from estructo.lajes import trelicada as tl

VIGOTAS = (0.61, 1.03, 3.97, 4.39, 4.81)


def _bloco(x0, x1, y0, y1):
    return SimpleNamespace(contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


CUBETAS = [_bloco(0.325, 4.875, 0.235, 0.565), _bloco(0.075, 4.875, 0.655, 0.985),
           _bloco(0.10, 4.875, 4.015, 4.345), _bloco(0.10, 4.85, 4.435, 4.765)]


def _arred(saida):
    return [(round(c, 6), round(b, 6), tuple(v if math.isinf(v) else round(v, 6) for v in lim) if lim else None)
            for c, b, lim in saida]


def test_degrau_da_ponta_e_ate_a_viga_como_o_tqs():
    saida = tl.travamentos_dos_enchimentos(CUBETAS, "x", VIGOTAS, 0.05, degraus=True, pontas=True, ate_a_viga=True)
    assert _arred(saida) == [(0.0875, 0.025, (-math.inf, 0.61)), (0.0875, 0.025, (3.97, 4.81)),
                             (0.2125, 0.225, (-math.inf, 0.61)), (4.8625, 0.025, (4.39, 4.81))]


def test_padrao_so_o_degrau_da_ponta():
    saida = tl.travamentos_dos_enchimentos(CUBETAS, "x", VIGOTAS, 0.05, degraus=True, pontas=True)
    assert _arred(saida) == [(0.0875, 0.025, (0.235, 0.61)), (0.0875, 0.025, (3.97, 4.81)),
                             (0.2125, 0.225, (0.235, 0.61)), (4.8625, 0.025, (4.39, 4.81))]


def test_sem_o_criterio_como_a_d2334():
    saida = tl.travamentos_dos_enchimentos(CUBETAS, "x", VIGOTAS, 0.05, degraus=True)
    assert _arred(saida) == [(0.0875, 0.025, (0.235, 0.61)), (0.0875, 0.025, (3.97, 4.81)),
                             (0.2125, 0.225, (0.235, 0.61))]


def test_criterio_no_catalogo():
    from estructo import criterios as cr
    assert cr.valor_efetivo("grelha_trelicada_travamento_degrau_ponta", [], "NBR 6118:2023").valor == 1.0
    assert cr.valor_efetivo("grelha_trelicada_travamento_ate_a_viga", [], "NBR 6118:2023").valor == 1.0   # D-2360
