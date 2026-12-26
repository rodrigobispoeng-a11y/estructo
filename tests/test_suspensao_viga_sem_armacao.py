"""Viga recusada (sem armação) que recebe outra não derruba o processamento das vigas (lição de 11/12/2026: um
elemento nunca derruba o edifício). Achado na OBRA-3 R02 rodando a CAL.9: `suspensoes` lia `vp.armacao.avisos` de uma
viga com `armacao = None` e o global parava no passo das vigas."""
from types import SimpleNamespace

from estructo.vigas import processamento as vpr


def test_viga_sem_armacao_nao_derruba_a_suspensao(monkeypatch):
    vp = SimpleNamespace(armacao=None, avisos=[], dimensionamento=None)
    proc = SimpleNamespace(vigas={"v1": vp})
    monkeypatch.setattr(vpr, "cargas_indiretas", lambda _proc: {"v1": [object()]})
    vpr.suspensoes(proc, None, SimpleNamespace(pavimentos=[]))
    assert vp.armacao is None and vp.avisos == []
