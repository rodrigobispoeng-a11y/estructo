"""PG.31 (11/12/2026): deslocamento na estação (2ª ordem global dos pilares, γz) com a seção e os nós pelo índice do
snapshot. Oráculo: a busca linear de antes (índice sem as seções), comparada bit a bit em todas as barras do pórtico."""
from __future__ import annotations

import pytest


def _portico():
    from test_fatia_laje import caso
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, _ter, _laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    snap, resultados, _combs, _av = pm.portico_resolvido(proj, ed)[:4]
    return snap, resultados


def test_deslocamentos_iguais_a_busca_linear():
    from estructo.analitico import combinacoes as cm
    snap, resultados = _portico()
    estacoes = []
    for b in snap.barras:
        if b.tipo == "elo_rigido":
            continue
        L = cm._comprimento(snap, b)
        estacoes += [cm.Estacao(b.id, x, "dir") for x in (0.0, L / 3, L / 2, L)]
    r = next(iter(resultados.values()))

    def todos():
        saida = []
        for e in estacoes:
            try:
                saida.append(cm.deslocamento_na_estacao(snap, r, e))
            except ValueError as erro:
                saida.append(str(erro))
        return saida
    rapido = todos()
    assert any(isinstance(x, tuple) for x in rapido)
    idx = cm._indice(snap)
    idx["secoes"], idx["nos"] = {}, None            # sem a seção no índice: a busca linear de antes
    assert todos() == rapido


def test_secao_que_falta_continua_sendo_erro():
    from dataclasses import replace

    from estructo.analitico import combinacoes as cm
    snap, resultados = _portico()
    b = next(b for b in snap.barras if b.tipo != "elo_rigido")
    outro = replace(snap, barras=tuple(replace(x, secao_id="NENHUMA") if x is b else x for x in snap.barras))
    with pytest.raises((StopIteration, RuntimeError, ValueError)):
        cm.deslocamento_na_estacao(outro, next(iter(resultados.values())), cm.Estacao(b.id, 0.0, "dir"))


def test_segunda_ordem_global_igual_sem_a_memoria(monkeypatch):
    """O γz de todas as combinações com os deslocamentos de cada caso guardados é o mesmo, bit a bit, da conta sem a
    memória (cada combinação refazendo os deslocamentos)."""
    import contextlib

    from test_fatia_laje import caso
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import desaprumo as dp
    proj, ed, _ter, _laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    snap, resultados, combs, _av = pm.portico_resolvido(proj, ed)[:4]
    com = dp.segunda_ordem_global(snap, resultados, combs)
    assert cm._DESLOCAMENTOS is None                  # a memória some com o bloco
    monkeypatch.setattr(cm, "deslocamentos_guardados", contextlib.nullcontext)
    sem = dp.segunda_ordem_global(snap, resultados, combs)
    assert repr(com) == repr(sem)


def test_memoria_dos_deslocamentos_por_identidade():
    from estructo.analitico import combinacoes as cm
    snap, resultados = _portico()
    r = next(iter(resultados.values()))
    b = next(b for b in snap.barras if b.tipo != "elo_rigido")
    with cm.deslocamentos_guardados():
        with cm.deslocamentos_guardados():           # dentro de outro: vale o de fora
            v = cm._deslocamento_do_caso(snap, r, cm.Estacao(b.id, 0.0, "dir"))
        def guardados():                              # PG.35: um dicionário por (snapshot, caso)
            return sum(len(g[2]) for g in cm._DESLOCAMENTOS.values())
        assert guardados() == 1
        assert cm._deslocamento_do_caso(snap, r, cm.Estacao(b.id, 0.0, "dir")) is v
        assert cm._deslocamento_do_caso(snap, r, cm.Estacao(b.id, -0.0, "dir")) == v
        assert guardados() == 2                       # o sinal do zero entra na chave
    assert cm._DESLOCAMENTOS is None
