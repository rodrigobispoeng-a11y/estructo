"""D-2413 (20/12/2026, FOR0003M.GRE do TQS V25 do modelo de geometria da obra-padrão, Piso 1; dados só no material
privado).

Na L1 nervurada, a faixa maciça y = 0,182 atravessa o P3 (40 × 40, faces x = 11,80 e 12,20) e tem a ponta plastificada
de 1 cm junto de cada face (barras 48 e 63, seção 5: 11,79 → 11,80 e 12,20 → 12,21). A nervura x = 11,743 passa SEM nó
por ela (barra 1256 de y = 0 a 0,819; barra 46 da faixa de 11,133 a 11,79): o cruzamento fica 4,7 cm antes do início
da ponta, dentro da «Dist min para intersec prox a ponta de barra» (5 cm). A nervura x = 12,352, 14,2 cm além da ponta
12,21, guarda o nó (barras 1303/1304 e 52/53). Com o nó a mais o Estructo mandava pela nervura 4,86 tf à V1 (TQS 0,37 no
caso NC1) e a V1 dava −49,4 kN de reação no P3 (TQS −27,7). Critério `grelha_cruzamento_ponta_nervurada` (1, como o
TQS; 0 cria o nó).

Caso montado à mão (oráculo pela geometria), a nervurada do D-2125 (intereixo 0,65, nervuras em x = 0,65·k, as quatro
células do centro sem fôrma, maciço de x = 1,30 a 2,60) com o P5 0,20 × 0,60 deslocado para x = 2,10 (faces x = 2,00 e
2,20), dentro do maciço como o P3:
- a nervura y = 1,95 atravessa o P5, com a ponta de 1 cm de 1,99 a 2,00;
- a linha x = 1,95 fica 5 cm antes da face, 4 cm antes do início da ponta: a y = 1,95 passa sem nó por ela (barra de
  1,30 a 1,99; o nó (1,95; 1,95) que sobra é só a divisão da x = 1,95 pela barra máxima, sem barra em y);
- a linha x = 2,60 fica 40 cm além da face: guarda o nó (2,60; 1,95);
- com o P5 em x = 2,12 (face 2,02, cruzamento 6 cm antes do início da ponta) a y = 1,95 tem nó em x = 1,95;
- com o critério desligado também.
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from tests.test_grelha_malha_dentro_do_pilar_d2125 import _caso
from tests.test_grelha_pavimento import _gerar, _no_em

pytestmark = pytest.mark.usefixtures("linha_na_face_antes_d2304")   # o caso-base do D-2125


def _p5_em(x, *criterios):
    proj, ed, cob, p5 = _caso(True)
    p5.x = x
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in criterios]
    return _gerar(proj, ed, cob)


def _barras_em_y(s, x, y):
    """Barras de laje ao longo de y = const que chegam ao ponto (x, y)."""
    ids = {n.id for n in _no_em(s, x, y)}
    return [b for b in s.barras if b.tipo == "grelha_laje" and {b.no_i, b.no_j} & ids
            and abs(s.no(b.no_i).y - s.no(b.no_j).y) < 1e-6]


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_cruzamento_ponta_nervurada"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_nervura_a_4_cm_da_ponta_passa_sem_no():
    s = _p5_em(2.10)
    assert s.erros == []
    assert _no_em(s, 1.99, 1.95) and _no_em(s, 2.00, 1.95)      # a ponta de 1 cm junto da face
    assert not _barras_em_y(s, 1.95, 1.95)
    assert _barras_em_y(s, 2.60, 1.95)                                  # longe da face, guarda o nó


def test_nervura_a_6_cm_da_ponta_guarda_o_no():
    s = _p5_em(2.12)
    assert s.erros == []
    assert _no_em(s, 2.01, 1.95) and _barras_em_y(s, 1.95, 1.95)


def test_com_o_criterio_desligado_o_no_fica():
    s = _p5_em(2.10, ("grelha_cruzamento_ponta_nervurada", 0.0))
    assert _barras_em_y(s, 1.95, 1.95)
