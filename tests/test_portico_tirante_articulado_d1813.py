"""D-1813 (11/12/2026, OBRA-9): o pilar «Só tração (tirante)» entra no pórtico como barra articulada nas duas pontas
(momentos fletores liberados em y e z; a torção fica presa para a barra não girar solta em torno do eixo).

Oráculo: o pórtico do TQS V22 da OBRA-9 original, Modelo VI (ESPACIAL/FOR0001.POR e .RSX, pasta privada). O P201
(14 × 30, pendurado na Cobertura, sustentando a V201 do Superior) é a barra 916, com a seção 51, a única do .POR com o
código de articulação no fim da linha; no caso 6 («Todas … - VTN») ela tem só a normal (−26,8 / 23,5 tf·9,81 kN) e
momentos e cortantes nulos nas duas pontas. No Estructo o lance levava 13,5 kN·m no topo.

Caso de teste: o da fatia 7 de pilares (`test_fatia_pilar_7._caso`): P1 e P2 30 × 30 em x = 0 e 10; P3 20 × 20 tirante
em x = 5, do Térreo (3,00) à Cobertura (6,00), pendurado na V1 30 × 100 e sustentando a V2 20 × 40. Uma força
horizontal F = 10 kN no nó do topo do P3 desloca o pórtico; a barra biarticulada sem carga no vão não tem cortante nem
momento (equilíbrio de uma barra com rótulas nas pontas: M(0) = M(L) = 0 e V = (M(L) − M(0))/L = 0).
"""
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Projeto

from test_fatia_pilar_7 import _caso

F = 10.0


def _resolver(regra: float | None):
    ed, p3 = _caso()
    crit = [] if regra is None else [Criterio("portico_tirante_articulado", regra, "edifício", ed.id)]
    s = portico.gerar(Projeto(edificios=[ed], criterios=crit), ed)
    barras = [b for b in s.barras if b.origem[0].motivo == "lance_pilar" and b.origem[0].elemento_id == p3.id]
    assert len(barras) == 1
    topo = max((s.no(barras[0].no_i), s.no(barras[0].no_j)), key=lambda n: n.z)
    snap = replace(s, casos=(ct.CasoAnalise("H", "ELU_horizontal"),),
                   cargas_nodais=(ct.CargaNodal("FH", "H", topo.id, (F, 0.0, 0.0), (0.0, 0.0, 0.0),
                                                (ct.OrigemAnalitica("T", 1, "carga", None, 0, 1, "teste"),)),))
    r = ss.resolver_snapshot(ct.com_hash(snap), "H")
    return barras[0], r.esforcos[barras[0].id]


def test_tirante_e_barra_articulada_sem_momento_nem_cortante():
    b, e = _resolver(None)                                     # padrão: como o TQS
    assert b.liberacoes_i == b.liberacoes_j == (False, False, False, False, True, True)
    for k in (1, 2, 4, 5, 7, 8, 10, 11):                       # Vy, Vz, My, Mz nas duas pontas
        assert e[k] == pytest.approx(0.0, abs=1e-6)


def test_regra_antiga_deixa_o_tirante_engastado():
    b, e = _resolver(0.0)
    assert b.liberacoes_i == b.liberacoes_j == (False,) * 6
    assert max(abs(e[k]) for k in (4, 5, 10, 11)) > 0.1
