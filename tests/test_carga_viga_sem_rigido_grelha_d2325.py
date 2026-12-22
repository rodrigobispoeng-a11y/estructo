"""VI.11z4 (D-2325, 15/12/2026): na GRELHA, a carga distribuída da viga só no trecho deformável, com a densidade do eixo
(a regra da D-2238, que só pegava no pórtico).

Na grelha o trecho rígido da viga dentro do pilar é um elo à parte (fora das barras da viga); a soma dos intervalos das
barras dava só o trecho deformável, e a densidade subia (o total da viga inteira voltava ao vão). Obra-padrão, Tipo,
caso permanente: 30,0 tf de alvenaria nas barras das vigas contra 28,55 tf no FOR0005M.GRE do TQS (GREFOR.LST),
0,5 tf/m × 57,1 m deformáveis.

Oráculo à mão: V1 de 4,0 m entre pilares de 0,60 × 0,60 com viga de h = 0,50: o trecho rígido vai do centro até a face
menos 0,3·h = 0,30 − 0,15 = 0,15 m de cada lado; a carga de 5 kN/m fica com 5 kN/m nas barras da viga, e o total delas
é 5·(4,0 − 2·0,15) = 18,5 kN (não os 20 kN do eixo inteiro).
"""
import math

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso, _pilar

Q = 5.0


def _grelha(regra: bool):
    proj, ed, cob, _laje = _caso(espacamento=0.5, pilares=False)
    fund = ed.pavimentos[0]
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund, b=0.60, h=0.60)
    v1 = next(v for v in cob.vigas if v.nome == "V1")
    v1.cargas.append(el.CargaAplicada("Permanente", Q, "alvenaria"))
    proj.criterios.append(Criterio("cargas_viga_sem_carga_no_rigido", regra, "edifício", ed.id))
    s = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, cob.id, 1), cob.id, 1)
    return s, v1


def _cargas_da_viga(s, viga):
    barras = {b.id: b for b in s.barras}
    out = []
    for c in s.cargas:
        b = barras[c.barra_id]
        if c.caso == "Permanente" and b.tipo == "grelha_viga" and c.origem[0].elemento_id == viga.id:
            ni, nj = s.no(b.no_i), s.no(b.no_j)
            out.append((-c.q[2], math.dist((ni.x, ni.y), (nj.x, nj.y))))
    return out


def test_grelha_carga_da_viga_so_no_trecho_deformavel_com_a_densidade_do_eixo():
    s, v1 = _grelha(True)
    cargas = _cargas_da_viga(s, v1)
    assert all(q == pytest.approx(Q, rel=1e-9) for q, _L in cargas)
    assert sum(L for _q, L in cargas) == pytest.approx(4.0 - 2 * 0.15, abs=1e-6)
    assert sum(q * L for q, L in cargas) == pytest.approx(Q * 3.7, rel=1e-9)


def test_grelha_criterio_nao_espalha_o_total_da_viga_inteira():
    s, v1 = _grelha(False)
    assert sum(q * L for q, L in _cargas_da_viga(s, v1)) == pytest.approx(Q * 4.0, rel=1e-9)
