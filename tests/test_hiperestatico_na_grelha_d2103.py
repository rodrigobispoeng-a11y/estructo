"""D-2103 (12/12/2026, OBRA-9 R02, decisão do Eng. Rodrigo «Sim, como o TQS»): o hiperestático de protensão que o
processamento calcula sozinho (`hiperestatico.pavimento_efetivo`, VI.10b3d) entra também na grelha das lajes, como o
caso HIPER do .GRE do TQS; o editor de lajes protendidas segue com o «Calcular hiperestático» (LP.4); a viga protendida
sob a RPU sai sem o caso (o VigaCalc já protende com o hiperestático do próprio cabo).

Oráculos (à mão no próprio teste):
- o caso da grelha é o mesmo do «Calcular hiperestático» gravado: os ENGAST (P·e) barra a barra iguais aos da grelha com
  a RPU calculada pelo editor (o cálculo é o mesmo, `calcular` sobre a grelha sem o caso);
- autoequilibrado: as reações verticais do caso somam zero (Lin & Burns, *Design of Prestressed Concrete Structures*,
  3ª ed., cap. 10: o hiperestático só tem reações autoequilibradas);
- combinações sem o caso: ELU1 = 1,4·G + 1,4·Q + 1,2·H e ELU1 (favorável) = 1,4·G + 1,4·Q + 0,9·H voltam a uma só,
  1,4·G + 1,4·Q (NBR 6118:2023, 11.7.1 e tabela 11.1).
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import hiperestatico as hp
from estructo.modelo import Criterio
from estructo.modelo import comandos as cmd
from estructo.modelo import protensao_lajes as pl


@pytest.fixture
def sobre_viga():
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes and any(len(v.pontos) == 2 for v in p.vigas))
    viga = max((v for v in pav.vigas if len(v.pontos) == 2), key=lambda v: math.dist(*v.pontos))
    (x0, y0), (x1, y1) = viga.pontos
    rpu = pl.RegiaoProtensaoUniforme(nome="RPU V", pontos=[(x0, y0), (x1, y1)], largura=0.3, cordoalhas_por_cabo=2,
                                     numero_cabos=4)
    pav.protendido = True
    pav.rpus.append(rpu)
    return proj, ed, pav, viga, rpu


def _eng(g):
    return {e.barra_id: (e.momento, e.momento_j) for e in g.snapshot.engastamentos if e.caso == hp.CASO}


def test_grelha_das_lajes_com_o_hiperestatico_do_processamento(sobre_viga):
    from estructo.vigas import processamento as vp
    proj, ed, pav, viga, rpu = sobre_viga
    g = vp.resolver_grelha(proj, ed, pav.id)
    assert not rpu.hiperestatico_calculado and not rpu.hiperestatico       # o modelo não muda
    assert hp.CASO in g.resultados and any("RPU V" in a and "pelo processamento" in a for a in g.avisos)
    barras = {b.id: b for b in g.snapshot.barras}
    eng = _eng(g)
    assert eng and all(barras[b].tipo == "grelha_viga" and barras[b].origem[0].elemento_id == viga.id for b in eng)
    r = g.resultados[hp.CASO]
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(0.0, abs=1e-6)
    por = {c.nome: dict(c.parcelas) for c in g.combinacoes}
    assert por["ELU1"][hp.CASO] == pytest.approx(1.2) and por["ELU1" + hp.FAVORAVEL][hp.CASO] == pytest.approx(0.9)
    # a viga sob a RPU é a das vigas protendidas que saem sem o caso
    assert hp.vigas_sob_rpu(g.snapshot) == {str(viga.id)}
    # o mesmo P·e do «Calcular hiperestático» do editor (grelha sem o caso, `automatico=False`)
    g0 = vp.resolver_grelha(proj, ed, pav.id, automatico=False)
    assert hp.CASO not in g0.resultados and any("RPU V" in a and "não calculado" in a for a in g0.avisos)
    from estructo import criterios as cr
    central = hp.central(proj, ed, pav)
    res = hp.calcular(g0, ed, pav, central, "12/12/2026")
    try:
        for ident, campos in res.alteracoes:
            cmd.aplicar(ed, cmd.alterar(ed, ident, **campos))
        g2 = vp.resolver_grelha(proj, ed, pav.id, automatico=False)
        e2 = _eng(g2)
        assert e2.keys() == eng.keys()
        for b, (mi, mj) in eng.items():
            assert e2[b][0] == pytest.approx(mi, abs=1e-6) and e2[b][1] == pytest.approx(mj, abs=1e-6)
    finally:
        rpu.hiperestatico, rpu.hiperestatico_calculado = {}, False
    assert cr.POR_CHAVE[hp.CRITERIO_GRELHA].padrao == "Sim"


def test_criterio_desligado_volta_a_lp4(sobre_viga):
    from estructo.vigas import processamento as vp
    proj, ed, pav, _viga, _rpu = sobre_viga
    proj2 = type(proj)(**{**vars(proj), "criterios": [*proj.criterios,
                                                      Criterio(hp.CRITERIO_GRELHA, "Não", "edifício", ed.id)]})
    g = vp.resolver_grelha(proj2, ed, pav.id)
    assert hp.CASO not in g.resultados and all(hp.CASO not in dict(c.parcelas) for c in g.combinacoes)


def test_combinacoes_sem_o_hiperestatico():
    combs = [cm.CombinacaoAnalise("ELU1", cb.ELU, (("G", 1.4), ("Q", 1.4)), "r"),
             cm.CombinacaoAnalise("CQP", cb.QUASE_PERMANENTE, (("G", 1.0), ("Q", 0.3)), "r")]
    com = hp.combinacoes_com_hiperestatico(combs, 1.2, 0.9)
    assert [c.nome for c in com] == ["ELU1", "ELU1" + hp.FAVORAVEL, "CQP"]
    sem = hp.sem_hiperestatico(com)
    assert [(c.nome, c.finalidade, dict(c.parcelas)) for c in sem] == [
        ("ELU1", cb.ELU, {"G": 1.4, "Q": 1.4}), ("CQP", cb.QUASE_PERMANENTE, {"G": 1.0, "Q": 0.3})]
