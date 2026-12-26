"""D-3018 (VI.11b2c11, 25/12/2026): a face da laje no lado comprido do pilar liga ao apoio da viga, e a P1 dela gira.

Oráculo: FOR0011MSE.GRE da OBRA-7 (TQS V26, só no material privado), P1 20 × 160 com centro em (0; 0) e a V901 começando no nó
30, em (0; 0,675):
- a linha da laje em y = 0,344 vai por RIGID, das faces (−0,10; 0,344) e (0,10; 0,344), ao nó 30, e não ao centro (22);
- a ligação 6517 (P1 da V901, 0,10 m) sai do nó 30 no vetor (0,096; 0,029), perpendicular ao RIGID da última face, de
  (0; 0,675) a (0,10; 0,344). À mão: direção (0,10; −0,331), comprimento 0,34578; à esquerda dela, 0,10·(0,331; 0,10)/0,34578
  = (0,0957; 0,0289);
- no nó 80, onde a viga TERMINA no pilar, a ligação 6536 é perpendicular à viga (0,10; 0), mesmo com faces da laje presas."""
import math
from types import SimpleNamespace as NS

import pytest

from estructo import criterios as cr
from estructo.analitico import contrato as ct
from estructo.analitico import modelo_vi as mv

OR = ct.OrigemAnalitica
Y_VIGA, Y_FACE = 0.675, 0.344


def _no(i, x, y):
    return ct.NoAnalitico(i, x, y, 0.0, mv.TODOS, "1", "pl", 0, ())


def _origem(eid, motivo):
    return NS(elemento_id=eid, ocorrencia=0, papel="barra", motivo=motivo)


def _barra(i, tipo, a, c, oi=None, oj=None, motivo=""):
    return ct.BarraAnalitica(i, tipo, a, c, (0.0, 0.0, 1.0), "s", "m", "f", (False,) * 6, (False,) * 6, None, None, None if oi is None else oi,
                             oj, (), "", (_origem("V", motivo),))


def _montagem(viga_termina=False, presas=("e", "d")):
    m = object.__new__(mv._Montagem)
    m.nos = {n.id: n for n in (_no("P", 0.0, 0.0), _no("C", 0.0, 0.0), _no("Q", 3.0, Y_VIGA), _no("e", -0.10, Y_FACE),
                              _no("d", 0.10, Y_FACE))}
    m.offsets = {"ov": ct.Offset("ov", "C", (0.0, Y_VIGA, 0.0), "eixo_pilar", (0.0, Y_VIGA, 0.0), "")}
    m.barras = [_barra("V", "portico", "Q", "C", None, "ov") if viga_termina else _barra("V", "portico", "C", "Q", "ov")]
    m.nos_centrais, m.p1_do_super = {"C"}, {"C": "L"}
    m.novas = [_barra("L", "portico", "P", "C", None, m._offset_p1_central("C", (1.0, 0.0), 0.10), "vi_viga_p1_central")]
    m.novas += [_barra("elo" + f, "elo_rigido", "P", f) for f in presas]
    m.faces_no_pilar = [(f, "P", (0.0, Y_VIGA, 0.0), _origem("L1", "malha_x_pilar"), frozenset({"V"})) for f in ("e", "d")]
    m.apoio_fora_do_centro, m.no_do_apoio = False, {}
    novos = []
    m.elo = lambda a, b, origem, motivo: novos.append((a, b))
    return m, novos


def _vetor_da_p1(m):
    return m.offsets[next(b for b in m.novas if b.id == "L").offset_j].vetor


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["portico_vi_face_no_apoio_da_viga"].padrao == 1.0


def test_faces_vao_ao_no_da_viga_e_a_p1_fica_perpendicular_ao_ultimo_rigid():
    m, novos = _montagem()
    assert _vetor_da_p1(m) == pytest.approx((0.0, -0.10, 0.0))        # antes: perpendicular à viga
    m.faces_no_apoio_da_viga()
    assert novos == [("C", "e"), ("C", "d")]
    assert [b.tipo for b in m.novas] == ["portico"]                   # os RIGID ao centro do pilar saíram
    v = _vetor_da_p1(m)                                               # do pilar à viga: o oposto do vetor do nó 30
    assert v[:2] == pytest.approx((-0.0957, -0.0289), abs=1e-4) and math.hypot(*v) == pytest.approx(0.10, abs=1e-5)


def test_viga_que_termina_no_pilar_mantem_a_p1_perpendicular_a_ela():
    m, novos = _montagem(viga_termina=True)
    m.faces_no_apoio_da_viga()
    assert len(novos) == 2 and _vetor_da_p1(m) == pytest.approx((0.0, -0.10, 0.0))


def test_face_presa_pela_ligacao_da_laje_lisa_nao_muda():
    m, novos = _montagem(presas=())
    m.faces_no_apoio_da_viga()
    assert novos == [] and _vetor_da_p1(m) == pytest.approx((0.0, -0.10, 0.0))


def test_face_liga_ao_pilar_que_a_alcanca_e_nao_ao_menor_mais_perto(monkeypatch):
    """Pilar de baixo com alcance 0,806 m (20 × 160) a 0,60 m da face; o que nasce em cima alcança 0,15 m e está a 0,40 m."""
    monkeypatch.setattr(mv, "_raio_do_pilar", lambda p: p)
    m = NS(nos={"baixo": _no("baixo", 0.0, 0.0), "cima": _no("cima", 0.0, 0.2)})
    pilares = [("baixo", 0.806), ("cima", 0.15)]
    assert mv._pilar_da_face(m, pilares, _no("f", 0.0, 0.6)) == ("baixo", 0.806)
    assert mv._pilar_da_face(m, pilares, _no("f", 0.0, 0.9)) is None
