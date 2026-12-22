"""D-2031 (VI.10b3o4): na grelha, a ponta da viga na face do pilar ou dentro dele apoia (G7) na face menos 0,3·h,
sem passar da projeção do centro do pilar, mesmo além do ponto desenhado (FOR0004M.GRE da Cobertura da OBRA-2, TQS
V26: V135 desenhada até 0,095 dentro do P1 com o nó de apoio em face + 0,3 × 0,96).

Oráculo (conta à mão): pilar P 60 × 60 centrado em (0, 0), faces em x, y = ±0,30.
- VA (h 0,50) desenhada de (0; −3) até (0; −0,25), 0,05 dentro da face y = −0,30: apoio em −0,30 + 0,3 × 0,50 = −0,15.
- VB (h 0,80) desenhada de (3; 0) até a face x = 0,30: apoio em 0,30 − 0,3 × 0,80 = 0,06.
- VC (h 0,50) desenhada de (0; 3) até (0; −0,10), além do centro: apoio em 0,30 − 0,15 = 0,15 (antes no centro, com
  trecho rígido até 0,15).
- VD (h 1,20) desenhada de (−3; 0) até a face x = −0,30: −0,30 + 0,36 passaria do centro; apoio no centro, x = 0.
Critério 0: apoio no ponto desenhado (VA −0,25; VB 0,30; VD −0,30) ou na projeção do centro (VC 0).
"""
import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pilar(ed, nome, x, y, fund, b, h):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
    ed.pilares.append(p)
    return p


def _apoios(criterio):
    ed = Edificio("D2031", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    if criterio is not None:
        proj.criterios.append(Criterio("grelha_apoio_alem_do_desenho", criterio, "edifício", ed.id))
    p = _pilar(ed, "P", 0.0, 0.0, fund, 0.60, 0.60)
    for i, (x, y) in enumerate(((0.0, -3.0), (3.0, 0.0), (0.0, 3.0), (-3.0, 0.0)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, 0.20, 0.20)
    for nome, h, pontos in (("VA", 0.50, [(0.0, -3.0), (0.0, -0.25)]), ("VB", 0.80, [(3.0, 0.0), (0.30, 0.0)]),
                            ("VC", 0.50, [(0.0, 3.0), (0.0, -0.10)]), ("VD", 1.20, [(-3.0, 0.0), (-0.30, 0.0)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=h, pontos=pontos))
    s = grelha.gerar(proj, ed, cob.id, 1)
    assert s.erros == []
    nos = {n.id: n for n in s.nos}
    return sorted((round(nos[v.no].x, 6) + 0.0, round(nos[v.no].y, 6) + 0.0) for v in s.vinculos
                  if v.origem[0].elemento_id == p.id)


def test_ponta_apoia_na_face_menos_0_3h_alem_do_desenho():
    assert _apoios(1.0) == sorted([(0.0, -0.15), (0.06, 0.0), (0.0, 0.15), (0.0, 0.0)])


def test_padrao_e_como_o_tqs():
    assert _apoios(None) == _apoios(1.0)


def test_criterio_desligado_apoia_no_desenho():
    assert _apoios(0.0) == sorted([(0.0, -0.25), (0.30, 0.0), (0.0, 0.0), (-0.30, 0.0)])
