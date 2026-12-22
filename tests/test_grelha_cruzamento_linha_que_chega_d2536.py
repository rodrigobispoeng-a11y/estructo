"""D-2536 (22/12/2026, TQS V25): na planta MACIÇA, a linha de laje que só CHEGA à face do pilar (laje de um lado só) também
não cria nó no cruzamento a até 5 cm da face, como a que o atravessa (D-2308).

Oráculo (FOR0003M.GRE do Tipo 1 do EST-OP-PROTENDIDAS-19V): P10 de borda, 105 × 40 em (8; 16), face y = 15,80; a linha
x = 7,70 vai direto de y = 15,40 à ponta em 15,79 (barra 4317), sem nó em y = 15,75, e a linha y = 15,75 passa direto de
x = 7,00 a 7,70 (barra 3221). O Estructo criava o nó: a faixa y = 15,75 descarregava no pilar pela laje e a V2 ficava com
5,10 tf no P10 (peso próprio), contra 7,23 no TQS (7,38 com o critério).

Caso (pela geometria): laje 4,00 × 2,50 com malha de 0,35, P1 de canto 0,60 × 0,80 em (0; 0), face x = 0,30; a linha
y = 0,35 só chega à face e a x = 0,35 fica 5 cm além dela. Com 0,56 de lado (face 0,28, a 7 cm) o nó fica."""
import pytest

from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _caso, _gerar, _no_em, _pilar

CHAVE = "grelha_cruzamento_junto_face_linha_que_chega"


def _p1_de_canto(b, *criterios):
    proj, ed, cob, _laje = _caso(espacamento=0.35, pilares=False)
    fund = ed.pavimentos[0]
    for i, (x, y) in enumerate(((4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=2):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    _pilar(ed, "P1", 0.0, 0.0, fund, fund, b=b, h=0.80)
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in criterios]
    return _gerar(proj, ed, cob)


def _liga(s, a, b):
    return any({x.no_i, x.no_j} == {a.id, b.id} for x in s.barras)


def test_linha_que_chega_sem_no_a_5_cm_da_face():
    s = _p1_de_canto(0.60)
    assert s.erros == []
    # a y = 0,35 vai da face (0,30) à ponta (0,31) e direto ao cruzamento seguinte, sem ligação em x = 0,35
    (face,), (ponta,), (seguinte,) = _no_em(s, 0.30, 0.35), _no_em(s, 0.31, 0.35), _no_em(s, 0.70, 0.35)
    assert _liga(s, face, ponta) and _liga(s, ponta, seguinte)


@pytest.mark.parametrize("b, criterios", [(0.60, ((CHAVE, 0.0),)), (0.56, ())])
def test_no_fica_com_o_criterio_desligado_ou_alem_de_5_cm(b, criterios):
    s = _p1_de_canto(b, *criterios)
    (ponta,), (no,) = _no_em(s, b / 2 + 0.01, 0.35), _no_em(s, 0.35, 0.35)
    assert _liga(s, ponta, no)
