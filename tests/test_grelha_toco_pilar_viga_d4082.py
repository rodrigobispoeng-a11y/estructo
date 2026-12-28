"""D-4082 (VI.11j6, 26/12/2026): o toco da laje entre a face do pilar e o eixo de uma viga guarda o nó com a linha que o cruza.

Oráculo do TQS V25: FOR0005M e FOR0006M.GRE da OBRA-6 (só no material privado): os três tocos cruzados das plantas lidas de 11 obras (7,7 a
10,7 cm) têm nó a 1,6 a 6,5 cm das pontas, contra os 5 cm da D-3126.

À mão, na laje da D-3126 (4,00 × 2,50 m, malha de 0,50 m com a primeira linha a d = 0,04 m do eixo da V1): um pilar 20 × 20 com a face de
baixo em y = 0,09 e centro em (2,00; 0,19). A linha x = 2,00 sai dele e chega à V1 num toco de 9 cm, cruzado a 4 cm da viga e a 5 cm do
pilar: nó em (2,00; 0,04). As outras seis transversais seguem sem nó (4 cm da ponta). Com a face em y = 0,115 o toco tem 11,5 cm, mais que
duas vezes os 5 cm, e vale a D-3126."""
import math

import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from tests.test_cruzamento_junto_da_viga_d3126 import _linha_perto_da_viga  # noqa: F401
from tests.test_grelha_pavimento import _caso, _de_tipo, _direcao, _gerar, _pilar

D = 0.04


def _grelha(face, ligado=1.0):
    proj, ed, cob, _laje = _caso(0.5, plastifica=False)
    cob.vigas[0].b = 0.04
    fund = ed.pavimentos[0]
    _pilar(ed, "P9", 2.0, face + 0.10, fund, fund)
    for chave, v in (("grelha_origem_y", D), ("grelha_cruzamento_toco_pilar_viga", ligado)):
        proj.criterios.append(Criterio(chave, v, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    return s


def _com_no(s):
    por_no = {}
    for b in _de_tipo(s, "grelha_laje"):
        for n in (b.no_i, b.no_j):
            por_no.setdefault(n, set()).add(_direcao(s, b))
    return sorted(round(n.x, 3) for n in s.nos if abs(n.y - D) < 1e-6 and 0.4 < n.x < 3.6 and por_no.get(n.id) == {"x", "y"})


def _comprimento(s):
    return sum(math.dist((s.no(b.no_i).x, s.no(b.no_i).y), (s.no(b.no_j).x, s.no(b.no_j).y)) for b in _de_tipo(s, "grelha_laje"))


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["grelha_cruzamento_toco_pilar_viga"].padrao == 1.0


@pytest.mark.parametrize("face, ligado, nos", [(0.09, 1.0, [2.0]), (0.09, 0.0, []), (0.115, 1.0, [])])
def test_no_so_no_toco_do_pilar_a_viga(face, ligado, nos):
    assert _com_no(_grelha(face, ligado)) == nos


def test_as_linhas_continuam_inteiras():
    com, sem = _grelha(0.09), _grelha(0.09, 0.0)
    assert _comprimento(com) == pytest.approx(_comprimento(sem), rel=1e-9)
    assert len({b.id for b in com.barras}) == len(com.barras)
    no = next(n for n in com.nos if math.dist((n.x, n.y), (2.0, D)) < 1e-6)
    assert sum(no.id in (b.no_i, b.no_j) for b in _de_tipo(com, "grelha_laje")) == 4
