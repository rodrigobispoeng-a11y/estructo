"""AUD (revisão do código, 24/12/2026): armadura de suspensão (NBR 6118:2023, 18.3.6) entre vigas armadas e protendidas,
e os critérios do projeto nos grampos.

Caso da fatia 2 (`test_fatia_viga_continua.caso`): a V1 20/50 apoia na V2 25/80 em s = 3,0 m da V2. As protendidas são
calculadas depois das outras, e a suspensão entre elas e as armadas não era posta. Oráculo à mão (D-405): cada grampo ø10
suspende 2·(π·1,0²/4)·(500/1,15/10) = 68,30 kN, n = ⌈Rd/68,30⌉, com Rd a soma das reações dos pilares da V2, que sem peso
próprio só recebe a V1."""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Criterio
from estructo.protensao import processamento as pp
from estructo.vigas import processamento as pr

from test_fatia_viga_continua import caso

F1 = 2 * (math.pi / 4) * (500 / 1.15 / 10)


def _proc(protendida: str, *criterios, q=10.0):
    proj, ed, ter, v1, v2 = caso(q=q, peso_proprio=True)
    proj.criterios += [Criterio(c, x, "edifício", ed.id) for c, x in criterios]
    {"V1": v1, "V2": v2}.get(protendida, v1).protensao = "Viga protendida" if protendida else "Não"
    proc = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    pp.processar_protendidas(proj, ed, proc)
    return proj, ed, proc, v1, v2


@pytest.mark.parametrize("protendida", ["V1", "V2"])
def test_suspensao_quando_uma_das_vigas_e_protendida(protendida):
    proj, ed, proc, v1, v2 = _proc(protendida)
    assert proc.vigas[v1.id].erro is None and proc.vigas[v2.id].erro is None
    arm = proc.vigas[v2.id].armacao
    (cg,) = pr.cargas_indiretas(proc)[v2.id]
    (g,) = arm.grampos
    assert cg.rd > 0 and g.suspensao == "V1" and g.phi == 10.0
    assert g.qtd == math.ceil(cg.rd / F1 - 1e-9)
    assert (g.s0 + g.s1) / 2 == pytest.approx(3.0)
    assert any(p.marca == arm.marca(g) and p.quantidade == g.qtd for p in arm.posicoes())      # vai à tabela


def test_repetir_nao_dobra_a_suspensao():
    """O detalhe da protendida refeito (editor de cabos) roda de novo a planta: a V2 armada fica com um grampo só."""
    proj, ed, proc, v1, v2 = _proc("V1")
    avisos = list(proc.vigas[v2.id].avisos)
    pp.processar_protendidas(proj, ed, proc, vigas=[v1.id])
    assert len(proc.vigas[v2.id].armacao.grampos) == 1
    assert proc.vigas[v2.id].avisos == avisos


def test_criterio_do_grampo_mais_leve_vale_no_processamento():
    """D-2002: ligado, a bitola de menor n·A1·C entre a do estribo e ø10; o critério era lido e não chegava ao cálculo."""
    *_r, proc, _v1, v2 = _proc("", ("vigas_suspensao_grampo_mais_leve", True), q=1.0)
    (leve,) = proc.vigas[v2.id].armacao.grampos
    *_r, proc, _v1, v2 = _proc("", q=1.0)
    (dez,) = proc.vigas[v2.id].armacao.grampos
    assert dez.phi == 10.0 and leve.phi < 10.0
    assert leve.qtd * leve.phi ** 2 * leve.comprimento < dez.qtd * dez.phi ** 2 * dez.comprimento
