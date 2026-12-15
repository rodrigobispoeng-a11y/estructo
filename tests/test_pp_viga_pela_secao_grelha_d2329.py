"""VI.11z6 (D-2329, 15/12/2026): na GRELHA, o peso próprio da viga é γ·bw·h por metro em cada barra deformável dela,
como o FOR*M.GRE do TQS V26 (obra-padrão: 0,188 tf/m = 0,15·0,50·2,5 em todas as barras de viga, também nos cruzamentos
com outras vigas). Antes, o volume sem os encontros (somatório) espalhado pelas barras dava de 4 a 6 % menos por metro.

Oráculo à mão (o caso do test_carga_viga_sem_rigido_grelha_d2325): V1 com a seção da barra (`bw`, `h` da alma) e
γ = 25 kN/m³ (padrão do Estructo); q = 25·bw·h em cada barra de viga; total = q·Σ comprimentos das barras."""
import math

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha
from estructo.modelo import Criterio
from test_grelha_pavimento import _caso, _pilar


def _grelha(regra: bool):
    proj, ed, cob, _laje = _caso(espacamento=0.5, pilares=False)
    fund = ed.pavimentos[0]
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund, b=0.60, h=0.60)
    v1 = next(v for v in cob.vigas if v.nome == "V1")
    proj.criterios.append(Criterio("cargas_viga_pp_pela_secao", regra, "edifício", ed.id))
    s = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, cob.id, 1), cob.id, 1)
    return s, v1


def _pp_da_viga(s, viga):
    barras = {b.id: b for b in s.barras}
    secoes = {x.id: x for x in s.secoes}
    out = []
    for c in s.cargas:
        b = barras[c.barra_id]
        if c.caso == "PP" and b.tipo == "grelha_viga" and c.origem[0].elemento_id == viga.id:
            ni, nj = s.no(b.no_i), s.no(b.no_j)
            d = dict(secoes[b.secao_id].dimensoes)
            out.append((-c.q[2], math.dist((ni.x, ni.y), (nj.x, nj.y)), d.get("bw", d.get("b")), d["h"]))
    return out


def test_pp_da_viga_por_metro_pela_secao_de_cada_barra():
    s, v1 = _grelha(True)
    pp = _pp_da_viga(s, v1)
    assert pp
    for q, _L, bw, h in pp:
        assert (bw, h) == pytest.approx((v1.b, v1.h))
        assert q == pytest.approx(25.0 * v1.b * v1.h, rel=1e-12)


def test_criterio_desligado_volta_ao_volume_do_somatorio():
    from estructo.cargas import somatorios as som
    s, v1 = _grelha(False)
    pp = _pp_da_viga(s, v1)
    q0 = pp[0][0]
    assert all(q == pytest.approx(q0, rel=1e-9) for q, *_ in pp)          # uniforme: o total espalhado
    proj, ed, cob, _ = _caso(espacamento=0.5, pilares=False)
    fund = ed.pavimentos[0]
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund, b=0.60, h=0.60)
    v = next(x for x in cob.vigas if x.nome == "V1")
    total_pp = sum(p.total for p in som.somar(proj, ed, cob.id).parcelas if p.elemento_id == v.id and p.caso == "PP")
    assert sum(q * L for q, L, *_ in pp) == pytest.approx(total_pp, rel=1e-9)
