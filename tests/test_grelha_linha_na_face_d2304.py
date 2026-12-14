"""VI.11j (D-2304, 14/12/2026): a linha da malha que cai exatamente sobre a face de uma viga sai, como o .GRE do TQS V26.

No FOR0003M.GRE da Transição da obra-padrão (vigas de 20 cm, malha de 35 cm a partir de x = 0 e y = 0) não há as linhas
y = 4,90 e x = 4,90, que cairiam nas faces da V5 (y = 5,00) e da V6 (x = 5,00): a malha vai de 4,55 a 5,25. Com vigas de
15 cm (Tipo, Piso 2, Cobertura) a linha 4,90 fica a 2,5 cm da face 4,925 e existe. No Estructo a linha sobre a face
ficava e, no P7, dava apoios de laje na face do pilar que tiravam carga da V6 (−7 % no P7).

Oráculo, à mão (caso de test_grelha_pavimento com espaçamento 0,30 m e a V5 de 20 cm em x = 2,00, faces 1,90 e 2,10):
linhas da malha em y nos múltiplos de 0,30; entre 1,5 e 2,5 seriam 1,80, 2,10 e 2,40; a 2,10 = 7 × 0,30 cai na face da
V5 e sai; ficam 1,80 e 2,40. Com o critério em 0, as três (comportamento anterior).
"""
from __future__ import annotations

import pytest
from test_grelha_pavimento import _caso, _de_tipo, _direcao, _gerar, _pontos

from estructo import criterios as cr
from estructo.modelo import Criterio
from estructo.modelo import elementos as el


def _linhas_y(criterio=None):
    proj, ed, cob, _laje = _caso(espacamento=0.30)
    cob.vigas.append(el.Viga("V5", b=0.20, h=0.50, pontos=[(2.0, 0.0), (2.0, 2.5)]))
    if criterio is not None:
        proj.criterios.append(Criterio("grelha_linha_na_face_viga_sai", criterio, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    return sorted({_pontos(s, b)[0][0] for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == "y"
                   and 1.5 < _pontos(s, b)[0][0] < 2.5})


def test_padrao_como_o_tqs():
    proj, ed, _cob, _laje = _caso()
    assert cr.valor_efetivo("grelha_linha_na_face_viga_sai", proj.criterios, ed.norma, edificio=ed.id).valor == 1.0


def test_linha_sobre_a_face_sai():
    assert _linhas_y() == pytest.approx([1.80, 2.40])


def test_criterio_desligado_mantem_a_linha():
    assert _linhas_y(0.0) == pytest.approx([1.80, 2.10, 2.40])
