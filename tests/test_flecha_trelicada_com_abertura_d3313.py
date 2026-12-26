"""D-3313: a flecha do pavimento com treliçada cortada por abertura usa o aço detalhado das vigotas, e não a taxa mínima."""
from __future__ import annotations

import math

import pytest

from estructo.lajes import armadura_grelha as ag
from estructo.modelo import comandos
from estructo.modelo import elementos as el
from estructo.modelo import enchimentos as en
from estructo.vigas import processamento as vp
from tests.test_calha_trelicada_ct3 import _edificio, _item


@pytest.fixture(scope="module", params=[0.0, 90.0], ids=["vigotas-em-x", "vigotas-em-y"])
def caso(request):
    """A L1 (5 × 5 m) com um shaft de 1 × 1 m no meio, que corta vigotas; ao lado, a L2 inteira."""
    from estructo.lajes import processamento as pl
    proj, ed, pav, _l2 = _edificio(_item(), request.param)
    l1 = next(x for x in pav.lajes if x.nome == "L1")
    pav.aberturas.append(el.Abertura("A1", laje_id=l1.id, contorno=[(2.0, 2.0), (3.0, 2.0), (3.0, 3.0), (2.0, 3.0)]))
    comandos.Historico(proj).executar(en.distribuir_nas_lajes(ed, [l1.id], _item(), 0.04, request.param, en.CriteriosDistribuicao()))
    proc = vp.resolver_grelha(proj, ed, pav.id)
    lajes = pl.processar_pavimento(proj, ed, pav.id, proc=proc)
    return proj, ed, proc, lajes, lajes.lajes[l1.id]


def _barras(snap, lp, coord):
    """[(u0, u1, barra)] da linha da vigota em `coord`, em ordem ao longo dela."""
    k = 0 if lp.trelicada.direcao == "x" else 1
    saida = []
    for b in snap.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != lp.laje_id:
            continue
        i, j = ((n.x, n.y) for n in (snap.no(b.no_i), snap.no(b.no_j)))
        if max(abs(i[1 - k] - coord), abs(j[1 - k] - coord)) < 1e-3:
            saida.append((min(i[k], j[k]), max(i[k], j[k]), b))
    return sorted(saida, key=lambda x: x[:2])


def test_o_aco_detalhado_chega_a_flecha_do_pavimento(caso):
    proj, ed, proc, _lajes, _lp = caso
    antes = len(proc.avisos)
    assert vp.armaduras_das_lajes(proc, proj, ed, 1)
    assert not [a for a in proc.avisos[antes:] if "taxa mínima" in a]


def test_a_vigota_cortada_leva_o_aco_dela_do_eixo_da_viga_ate_a_abertura(caso):
    _proj, _ed, proc, lajes, lp = caso
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    tr = lp.trelicada
    cortadas = [v for v in tr.vigotas if v.trecho is not None]
    assert len({round(v.coord, 4) for v in cortadas}) >= 2 and len(cortadas) >= 4            # dois pedaços por linha
    conferidas = 0
    for v in cortadas:
        # à mão: 2 fios do banzo e a adicional por vigota, a cada intereixo, vezes a largura tributária da barra
        area = 2 * math.pi * (tr.trelica.phi_inferior / 1000) ** 2 / 4 + v.adicional[0] * math.pi * (v.adicional[1] / 1000) ** 2 / 4
        antes_do_furo = v.trecho[0] < 2.0
        do_pedaco = [(a, z, b) for a, z, b in _barras(proc.snapshot, lp, v.linha_grelha)
                     if (z <= v.trecho[1] + 1e-3 if antes_do_furo else a >= v.trecho[0] - 1e-3)]
        assert do_pedaco and (do_pedaco[0][0] < 1e-3 if antes_do_furo else do_pedaco[-1][1] > 5.0 - 1e-3)        # começa no eixo da viga
        for _a, _z, b in do_pedaco:
            assert arm[b.id].as_inf == pytest.approx(area / tr.secao.intereixo * b.largura_tributaria, rel=1e-6)
            conferidas += 1
    assert conferidas >= 8


def test_nada_de_aco_de_vigota_dentro_da_abertura(caso):
    lp = caso[4]
    d = lp.trelicada.direcao
    for r in ag._regioes_vigotas(lp, 0.025):
        assert r.direcao == d
        for t in {round(v.coord, 4) for v in lp.trelicada.vigotas if v.trecho is not None}:
            assert not r.cobre(*((2.5, t) if d == "x" else (t, 2.5)))


def test_laje_recortada_leva_cada_vigota_ate_as_vigas_dela():
    """Na laje em L, sem abertura nenhuma, cada vigota tem o seu trecho: a leitura falhava do mesmo jeito."""
    from estructo.lajes import processamento as pl
    from tests.test_trelicada_recortada_tr2 import _l_trelicada
    proj, ed, pav, laje = _l_trelicada(0.5)[:4]
    proc = vp.resolver_grelha(proj, ed, pav.id)
    lp = pl.processar_pavimento(proj, ed, pav.id, proc=proc).lajes[laje.id]
    antes = len(proc.avisos)
    assert vp.armaduras_das_lajes(proc, proj, ed, 1)
    assert not [a for a in proc.avisos[antes:] if "taxa mínima" in a]
    vaos = {(round(r.u0, 3), round(r.u1, 3)) for r in ag._regioes_vigotas(lp, 0.025)}
    d = 0 if lp.trelicada.direcao == "x" else 1
    eixos = {round(p[d], 3) for p in laje.contorno}
    assert len(vaos) == 2 and {u for v in vaos for u in v} <= eixos            # dois comprimentos, sempre de eixo a eixo de viga
