"""VE.27 (22/12/2026): a 1ª visita a cada caso não para a troca de combinação do visualizador de esforços."""
import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import visualizador_esforcos as ve
from estructo.analitico import visualizador_grelha as vg
from test_ve_visualizador_rapido import grelha  # noqa: F401  (a grelha de duas plantas)


def test_preparo_guardado_da_os_mesmos_esforcos(grelha):  # noqa: F811
    """`cm.esforcos_em_bloco` com um `preparo` só para todos os casos × `cm.esforcos_na_estacao` (oráculo: estação a
    estação): os mesmos números bit a bit, com o sinal do zero."""
    snap, res, _c, _a = grelha
    grupos = [(b.id, cm.estacoes(snap, b.id, 5)) for b in snap.barras if b.tipo != "elo_rigido"]
    preparo: dict = {}
    assert len(res) > 1
    for r in res.values():
        S = cm.esforcos_em_bloco(snap, r, grupos, preparo).tolist()
        um = [[float(v) for v in cm.esforcos_na_estacao(snap, r, e)] for _b, ests in grupos for e in ests]
        assert S == um
        assert all(math.copysign(1.0, a) == math.copysign(1.0, b) for x, y in zip(S, um) for a, b in zip(x, y))
    assert preparo


@pytest.mark.parametrize("grandeza", ["My", "D"])
def test_casos_adiantados_nao_se_refazem(grelha, grandeza, monkeypatch):  # noqa: F811
    """Depois de `adiantar_casos`, a cena de qualquer caso sai igual à de um avaliador novo, sem calcular mais nada."""
    snap, res, _c, _a = grelha
    tipos, k = ("pilar", "viga", "laje"), ve.GRANDEZAS[grandeza][1]
    esperado = {}
    for caso in res:
        c = ve.cena(snap, res, vg.combinacao_do_caso(caso), grandeza)
        esperado[caso] = [(p.base, p.valor, p.deslocado) for d in c.diagramas.values() for p in d.pontos]
    av = ve.avaliador(snap, res)
    av.adiantar_casos(snap, 4, tipos, None, None, k)

    def nao(*_a, **_k):
        raise AssertionError("caso calculado de novo")
    monkeypatch.setattr(cm, "esforcos_em_bloco", nao)
    monkeypatch.setattr(ve._Avaliador, "_encher_translacoes", nao)
    for caso in res:
        c = ve.cena(snap, res, vg.combinacao_do_caso(caso), grandeza, avaliador=av)
        assert [(p.base, p.valor, p.deslocado) for d in c.diagramas.values() for p in d.pontos] == esperado[caso]
