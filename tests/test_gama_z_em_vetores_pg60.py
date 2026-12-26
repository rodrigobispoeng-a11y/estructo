"""PG.60 (24/12/2026): as somas do γz em vetores (`gama_z_em_vetores`). Oráculo: o laço em Python de `desaprumo.gama_z`,
que segue no código para as obras pequenas, comparado bit a bit (o `repr` do float é exato)."""
from __future__ import annotations

from dataclasses import replace

import pytest

pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240")     # o desaprumo no pórtico (AT.3, D-2242)


_FEITO: list = []


@pytest.fixture
def portico(padroes_antes_da_d2240):
    from test_gama_z_rapido_pg35 import _portico
    if not _FEITO:                              # uma vez para todos, já com os padrões trocados
        _FEITO.append(_portico())
    return _FEITO[0]


def _com_cargas(snap, momento=False):
    """O pórtico com cargas parciais, encavaladas e concentradas, cortes repetidos, em barras de todos os tipos."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import contrato as ct
    base = snap.cargas[0]
    verticais = [k.id for k in snap.casos if k.id in ("PP", "Permanente", "Variável")]
    cargas, conc = list(snap.cargas), list(snap.cargas_concentradas)
    for i, b in enumerate(snap.barras):
        L = cm._comprimento(snap, b)
        for j, caso in enumerate(verticais):
            a = L * (0.1 + 0.07 * ((i + j) % 5))
            cargas.append(replace(base, id=f"t{i}-{j}", barra_id=b.id, caso=caso, q=(0.3 * j, 0.1, -1.7 - i % 7),
                                  trecho=(a, a + 0.41 * L)))
            if i % 3 == 0:
                conc.append(ct.CargaConcentrada(f"c{i}-{j}", caso, b.id, a if j else 0.77 * L, (0.2, 0.0, -3.1 - j),
                                                (0.0, 0.0, 0.0), base.origem))
    if momento:                                 # momento no vão: a barra vai pelo deslocamento linear entre as pontas
        for k, b in enumerate(snap.barras[::5]):
            conc.append(ct.CargaConcentrada(f"m{k}", "Permanente", b.id, 0.2 * cm._comprimento(snap, b),
                                            (0.0, 0.0, -2.0), (0.0, 1.5, 0.0), base.origem))
    return ct.com_hash(replace(snap, cargas=tuple(cargas), cargas_concentradas=tuple(conc)))


def _dos_dois_jeitos(monkeypatch, fazer):
    """(em vetores, pelo laço), conferindo que o primeiro não caiu no laço."""
    from estructo.analitico import gama_z_em_vetores as gv
    somas, usadas = gv.somas, []

    def contar(*a):
        r = somas(*a)
        usadas.append(r is not None)
        return r
    monkeypatch.setattr(gv, "somas", contar)
    monkeypatch.setattr(gv, "MINIMO", 0)
    rapido = fazer()
    assert usadas and all(usadas)
    monkeypatch.setattr(gv, "MINIMO", 10 ** 9)
    n = len(usadas)
    antes = fazer()
    assert len(usadas) == n
    return rapido, antes


def _resolver(snap):
    from estructo.analitico import combinacoes as cm
    return cm.resolver_casos(snap)


@pytest.mark.parametrize("cargas", ["do pórtico", "parciais", "com momento"])
def test_segunda_ordem_global_em_vetores(portico, monkeypatch, cargas):
    from estructo.analitico import desaprumo as dp
    snap, resultados, combs = portico
    if cargas != "do pórtico":
        snap = _com_cargas(snap, momento=cargas == "com momento")
        resultados = _resolver(snap)
    rapido, antes = _dos_dois_jeitos(monkeypatch, lambda: dp.segunda_ordem_global(snap, resultados, combs, pavimentos=2))
    assert repr(rapido) == repr(antes)
    assert any(g.valor is not None for g in rapido[0])
    if cargas == "com momento":
        assert any("S6-GAMA-Z-LINEAR" in a for g in rapido[0] for a in g.avisos)


def test_deslocamentos_de_outra_combinacao_e_fora_do_bloco(portico, monkeypatch):
    """O uso do FAVt: cargas de uma combinação e deslocamentos de outra, sem e com a memória do bloco."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import desaprumo as dp
    snap, _r, combs = portico
    snap = _com_cargas(snap)
    resultados = _resolver(snap)
    hor = dp.horizontais(snap, [k.id for k in snap.casos])
    c = next(c for c in combs if any(n in hor for n, _f in c.parcelas))
    outras = [replace(c, parcelas=tuple(p for p in c.parcelas if p[0] in hor)),
              replace(c, parcelas=tuple((n, 0.75) for n, _f in c.parcelas if n not in hor))]

    def fazer():
        soltas = [dp.gama_z(snap, resultados, c, deslocamentos=o) for o in outras]
        with cm.deslocamentos_guardados():
            juntas = [dp.gama_z(snap, resultados, x, deslocamentos=o) for x in (c, outras[0]) for o in (*outras, None)]
        return soltas, juntas
    rapido, antes = _dos_dois_jeitos(monkeypatch, fazer)
    assert repr(rapido) == repr(antes)


def test_sem_acao_horizontal(portico, monkeypatch):
    from estructo.analitico import desaprumo as dp
    snap, resultados, combs = portico
    hor = dp.horizontais(snap, [k.id for k in snap.casos])
    c = replace(combs[0], parcelas=tuple(p for p in combs[0].parcelas if p[0] not in hor))
    rapido, antes = _dos_dois_jeitos(monkeypatch, lambda: dp.gama_z(snap, resultados, c))
    assert repr(rapido) == repr(antes)
    assert any("S6-GAMA-Z-SEM-HORIZONTAL" in a for a in rapido.avisos)


@pytest.mark.parametrize("cargas", ["parciais", "com momento"])
def test_deslocamentos_do_caso_em_matriz(portico, monkeypatch, cargas):
    """PG.71: os deslocamentos de cada caso nos pontos do γz saem das matrizes, bit a bit os da conta barra a barra
    (`combinacoes._preparos_em_bloco`), com as mesmas barras recusadas."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import gama_z_em_vetores as gv
    from estructo.analitico.solver.tabela import Tabela, _indice
    import numpy as np
    snap, _r, _c = portico
    snap = _com_cargas(snap, momento=cargas == "com momento")
    resultados = _resolver(snap)
    for r in resultados.values():                # em matriz qualquer que seja o tamanho do pórtico
        if not isinstance(r.locais, Tabela):
            chaves = list(r.locais)
            object.__setattr__(r, "locais", Tabela(_indice(chaves), np.array([r.locais[k] for k in chaves]), False))
    g = gv.CargasDoGamaZ(snap)
    g.pontos_de([k for k in resultados][:1])     # duas filas de pontos
    g.pontos_de(resultados)
    recusadas = 0
    for r in resultados.values():
        for f in range(len(g.fila)):
            recusa, uvw = g._do_caso_em_matriz(r, f)
            with monkeypatch.context() as m:
                m.setattr(gv.CargasDoGamaZ, "_do_caso_em_matriz", lambda *a: None)
                g.desl.clear()
                quais, ref = g._do_caso(r, f)
            assert g.fila[f][0][recusa].tolist() == quais.tolist()
            assert uvw.tobytes() == ref.tobytes() and ref.any()
            recusadas += len(quais)
    assert len(g.fila) == 2 and (recusadas > 0 or cargas == "parciais")


@pytest.mark.parametrize("ligado", [True, False])
def test_coletor_volta_ao_estado_de_antes(ligado):
    import gc

    from estructo.analitico import gama_z_em_vetores as gv
    antes, vistos = gc.isenabled(), []
    f = gv._sem_coletor(lambda x: vistos.append(gc.isenabled()) or 1 / x)
    try:
        (gc.enable if ligado else gc.disable)()
        assert f(2) == 0.5 and gc.isenabled() is ligado
        with pytest.raises(ZeroDivisionError):
            f(0)
        assert gc.isenabled() is ligado and vistos == [False, False]
    finally:
        (gc.enable if antes else gc.disable)()
