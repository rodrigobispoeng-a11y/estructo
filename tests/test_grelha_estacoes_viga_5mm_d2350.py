"""VI.11z17 (D-2350): a linha de laje que chega a uma viga a 5 mm de um nó já existente nela fica com o seu nó, como o
TQS V26; só abaixo de 4 mm (critério `grelha_distancia_estacoes_viga`) usa o nó vizinho.

Oráculo (FOR0004M.GRE do TQS V26, obra-padrão, Piso 2): a V8 (eixo x = 15,00) recebe a faixa da maciça em y = 2,800
(nó 489) e a nervura de travamento da nervurada do outro lado em y = 2,805 (nó 458), ligados pela barra 2804 da própria
viga, de 5 mm (seção 9). O Estructo fundia os dois (D-1434, 1 cm): a laje dos dois lados ficava contínua no mesmo nó,
sem a torção da viga entre elas, e a V8 vão 1 levava em y = 2,8 uma carga 33 % maior que a do TQS (PP: salto do
cortante 2,65 × 2,00 tf; Mk+ 33,04 × 30,50 kN·m).

Caso reduzido (o da D-1224 com a malha da maciça a 0,351667 m): a linha y = 3 × 0,351667 = 1,055 chega à V4 a 5 mm da
vigota da treliçada em y = 1,05 (0,21 + 2 × 0,42). À mão: |1,055 − 1,050| = 0,005 ≥ 0,004 → dois nós na V4; com o
critério a 1 cm, 0,005 < 0,010 → um nó só.
"""
import pytest

from estructo.modelo import Criterio
from tests.test_grelha_montagem_tr3 import _caso_8_mm, _gerar, _resolve

pytestmark = pytest.mark.usefixtures("plastifica_face_ao_eixo")

ESPACAMENTO = 1.055 / 3


def _ys_v4(proj, ed, cob):
    s = _gerar(proj, ed, cob)
    v4 = next(v for v in cob.vigas if v.nome == "V4")
    return sorted({round(s.no(n).y, 6) for b in s.barras_de(v4.id) for n in (b.no_i, b.no_j)})


def test_linhas_a_5_mm_ficam_cada_uma_no_seu_no_como_o_tqs():
    proj, ed, cob = _caso_8_mm(ESPACAMENTO)
    ys = _ys_v4(proj, ed, cob)
    assert {1.05, 1.055} <= set(ys)
    _resolve(proj, ed, cob)                    # a barra de 5 mm da viga não deixa a grelha singular


def test_com_1_cm_as_duas_usam_o_mesmo_no():
    proj, ed, cob = _caso_8_mm(ESPACAMENTO)
    proj.criterios.append(Criterio("grelha_distancia_estacoes_viga", 0.010, "edifício", ed.id))
    ys = _ys_v4(proj, ed, cob)
    assert len({1.05, 1.055} & set(ys)) == 1
