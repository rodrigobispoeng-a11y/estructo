"""VI.11d2o (22/12/2026, D-2550): junto da face do pilar que NASCE na laje a malha não cria nó a até 5 cm, como o TQS.

Oráculo pela geometria do modelo de transição da obra-padrão (malha de 35 cm; P16 a P19, 20 × 20, nascendo na laje maciça
da Cobertura), conferido no .GRE do TQS V26 (dados só no material privado):
- P17 em (11; 7), faces x = 10,90 e 11,10: a linha y = 7,00 atravessa o pilar. A x = 10,85 está a 5 cm da face e passa direto,
  de y = 6,65 a 7,35, sem nó em (10,85; 7,00); a x = 11,20 está a 10 cm e guarda o nó (11,20; 7,00).
- P19 em (7; 11): o mesmo com os eixos trocados: sem nó em (7,00; 10,85), com nó em (7,00; 11,20).
- P16 em (7; 7): as duas linhas passam pelo centro, as vizinhas estão a 25 cm da face: nada muda.
- P18 em (11; 11): nenhuma linha passa pela seção: os quatro nós em volta ficam.
"""
from __future__ import annotations

import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio


def _malha(*criterios):
    from tools.obra_padrao_trans_tqs import projeto_transicao
    proj = projeto_transicao(1)
    e = proj.edificios[0]
    proj.criterios += [Criterio(k, v, "edifício", e.id) for k, v in criterios]
    cob = next(p for p in e.pavimentos if p.nome == "Cobertura")
    return grelha.gerar(proj, e, cob.id)


def _nos_perto(g, x, y, raio=0.30):
    return sorted((round(n.x, 3), round(n.y, 3)) for n in g.nos if max(abs(n.x - x), abs(n.y - y)) < raio)


def _barra_direta(g, a, b):
    def e(no, p):
        return abs(g.no(no).x - p[0]) < 1e-6 and abs(g.no(no).y - p[1]) < 1e-6
    return [q for q in g.barras if q.tipo == "grelha_laje" and (e(q.no_i, a) and e(q.no_j, b) or e(q.no_i, b) and e(q.no_j, a))]


@pytest.fixture(scope="module")
def malha():
    return _malha()


def test_sem_no_a_5_cm_da_face(malha):
    assert malha.erros == []
    assert _nos_perto(malha, 11.0, 7.0) == [(11.2, 7.0)]
    assert _nos_perto(malha, 7.0, 11.0) == [(7.0, 11.2)]
    assert len(_barra_direta(malha, (10.85, 6.65), (10.85, 7.35))) == 1
    assert len(_barra_direta(malha, (6.65, 10.85), (7.35, 10.85))) == 1


def test_pilares_sem_linha_junto_da_face_nao_mudam(malha):
    assert _nos_perto(malha, 7.0, 7.0) == [(7.0, 7.0)]
    assert _nos_perto(malha, 11.0, 11.0) == [(10.85, 10.85), (10.85, 11.2), (11.2, 10.85), (11.2, 11.2)]


def test_criterio_desligado_guarda_o_no():
    g = _malha(("grelha_cruzamento_junto_pilar_nasce_laje", 0.0))
    assert _nos_perto(g, 11.0, 7.0) == [(10.85, 7.0), (11.2, 7.0)]
    assert _nos_perto(g, 7.0, 11.0) == [(7.0, 10.85), (7.0, 11.2)]
