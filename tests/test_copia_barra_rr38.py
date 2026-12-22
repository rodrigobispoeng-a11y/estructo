"""RR.38 (16/12/2026, desempenho das flechas do processamento global): o caso do caminho incremental sai sem o hash que
ninguém lê e a barra com o fator novo sai por uma cópia rasa direta (objeto novo com o mesmo __dict__). Sem oráculo
novo: o resultado tem de ser o MESMO, bit a bit, do caminho de antes (que segue com os oráculos de
`test_flechas_grelha_nl`)."""
from __future__ import annotations

import copy
from dataclasses import replace

import pytest

from estructo.analitico import els_grelha as eg
from estructo.lajes import armadura_grelha as ag
from estructo.lajes import processamento as lp
from estructo.vigas import processamento as vp

from test_fatia_laje import caso

pytestmark = pytest.mark.usefixtures("faixas_d444")


@pytest.fixture(scope="module")
def pav():
    proj, ed, ter, _laje = caso(lx=4.0, ly=16.0, hv=3.0, h=0.10, carga=4.0, peso_vigas=False)
    proc = vp.resolver_grelha(proj, ed, ter.id)
    lajes = lp.processar_pavimento(proj, ed, ter.id, proc=proc)
    qp = next(c for c in proc.combinacoes if c.nome == "QP1")
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    return proj, ed, proc, qp, arm


def test_incremental_igual_ao_de_antes(pav, monkeypatch):
    """O caminho incremental inteiro (5 etapas, fissurando) com o hash do caso e a cópia de antes (`copy.copy`): o
    mesmo resultado, em `repr`; a cópia nova é igual campo a campo à do `copy.copy`."""
    proj, ed, proc, qp, arm = pav
    c = replace(qp, parcelas=tuple((k, 2.0 * f) for k, f in qp.parcelas))
    novo = eg.resolver_incremental(proc.snapshot, c, proj, ed, arm, etapas=5)
    b = next(x for x in proc.snapshot.barras if x.tipo in eg.TIPOS)
    base = {b.id: 1.0}
    conjunto = b.modificadores[0][0]
    rasa = eg._barra_com_fator(b, base, conjunto, 0.5)
    assert type(rasa) is type(b) and rasa == replace(b, modificadores=rasa.modificadores) and rasa is not b
    assert rasa.__dict__.keys() == b.__dict__.keys()

    preparar = eg._preparar
    monkeypatch.setattr(eg, "_preparar", lambda *a, hash_=True: preparar(*a))

    def barra_de_antes(b, base, conjunto, fator):
        mods = tuple((k, (v[0], base[b.id] * fator, v[2], v[3]) if k == conjunto else v) for k, v in b.modificadores)
        nova = copy.copy(b)
        object.__setattr__(nova, "modificadores", mods)
        return nova
    monkeypatch.setattr(eg, "_barra_com_fator", barra_de_antes)
    antes = eg.resolver_incremental(proc.snapshot, c, proj, ed, arm, etapas=5)
    assert any(v < 1.0 for v in novo.fatores.values())
    assert repr(novo) == repr(antes)
