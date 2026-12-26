"""PB.2d (rodadas PB.2d e PB.2d2 no TQS V26, 05/12/2026): o FXEXTME da Fundação parava sempre que um pilar marcado
para nascer em fundação («Pilar, sapata, bloco, tubulão ou cortina») não tinha sapata ou bloco embaixo; com os
mesmos pilares vinculados no solo, só uma sapata ou só blocos passaram. A ida do Estructo já manda assim; a montagem
protege o pacote editado à mão ou antigo."""
from __future__ import annotations

from tests.test_tqs_ponte_fundacoes_pb2 import _edificio, ida, mt


def _nasce(ops):
    return {op[2]: op[16] for op in ops if op[0] == "pilar"}


def test_pilar_marcado_em_fundacao_sem_fundacao_vai_vinculado_no_solo():
    d = ida.pacote(_edificio())
    d["plantas"][0]["fundacoes"] = [f for f in d["plantas"][0]["fundacoes"] if f["nome"] != "B1"]   # tira o bloco do P2
    ops, avisos = mt.plano(d)
    assert _nasce(ops) == {"P1": mt.NASCE_EM_FUNDACAO, "P2": "Vinculado no solo"}
    assert any(a.startswith("P2: marcado para nascer em fundação") for a in avisos)
    assert not any(a.startswith("P1: marcado") for a in avisos)


def test_ida_do_estructo_nao_dispara_a_protecao():
    ops, avisos = mt.plano(ida.pacote(_edificio()))
    assert set(_nasce(ops).values()) == {mt.NASCE_EM_FUNDACAO}
    assert not any("marcado para nascer em fundação" in a for a in avisos)
