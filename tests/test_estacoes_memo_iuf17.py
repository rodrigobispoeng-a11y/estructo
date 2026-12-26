"""IU.F17 (05/12/2026, desempenho): o esforço de cada caso numa estação é calculado uma vez para todas as combinações
(`esforcos_combinados(..., memo)`, usado na leitura das vigas, na envoltória e nos esforços dos pilares). Otimização
que não muda nenhum valor; oráculo: a mesma chamada sem memória, no próprio teste, comparada bit a bit."""


def _caso():
    from test_fatia_laje import caso                # planta com laje sobre vigas e pilares (fatia de lajes)
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, _ter, _laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    snap, resultados, combs, _av = pm.portico_resolvido(proj, ed, extras=False)
    return snap, resultados, combs


def test_combinados_com_memoria_iguais_e_reaproveitados(monkeypatch):
    from estructo.analitico import combinacoes as cm
    snap, resultados, combs = _caso()
    b = snap.barras[0]
    L = cm._comprimento(snap, b)
    ests = [cm.Estacao(b.id, x, lado) for x in (0.0, 0.37 * L, L) for lado in ("esq", "dir")]
    oraculo = [[cm.esforcos_combinados(snap, resultados, c, e) for c in combs] for e in ests]
    chamadas = []
    original = cm.esforcos_na_estacao
    monkeypatch.setattr(cm, "esforcos_na_estacao", lambda s, r, e: chamadas.append((r.caso, e)) or original(s, r, e))
    memo: dict = {}
    com = [[cm.esforcos_combinados(snap, resultados, c, e, memo) for c in combs] for e in ests]
    assert [[tuple(v.hex() for v in t) for t in linha] for linha in com] == \
        [[tuple(v.hex() for v in t) for t in linha] for linha in oraculo]
    casos = {caso for c in combs for caso, _f in c.parcelas}
    assert len(chamadas) == len(ests) * len(casos)         # um por caso e estação, não um por combinação
    env = cm.envoltoria(snap, resultados, combs, ests)
    monkeypatch.undo()
    assert env == cm.envoltoria(snap, resultados, combs, ests)


def test_memoria_nao_mistura_resultados_de_outro_calculo():
    from dataclasses import replace

    from estructo.analitico import combinacoes as cm
    snap, resultados, combs = _caso()
    b = snap.barras[0]
    e = cm.Estacao(b.id, 0.0, "dir")
    memo: dict = {}
    cm.esforcos_combinados(snap, resultados, combs[0], e, memo)
    # outro dict de resultados com o mesmo nome de caso e esforços dobrados: a memória não pode devolver o anterior
    dobrados = {k: replace(r, esforcos={i: tuple(2 * v for v in f) for i, f in r.esforcos.items()})
                for k, r in resultados.items()}
    assert cm.esforcos_combinados(snap, dobrados, combs[0], e, memo) == \
        cm.esforcos_combinados(snap, dobrados, combs[0], e)
