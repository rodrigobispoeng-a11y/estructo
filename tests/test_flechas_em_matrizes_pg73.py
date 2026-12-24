"""PG.73: flechas e aço das lajes da OBRA-7 com as contas em matrizes. Oráculo: a conta de antes, estação a estação e tupla
a tupla, no próprio teste; os números têm de sair iguais em bytes e no tipo (o `sum()` do Python só compensa `float`)."""
from __future__ import annotations

import struct
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico.solver import tabela as tb
from test_solver_snapshot import _pilar_isolado


def _bytes(v):
    return [(type(x), struct.pack("<d", x)) for x in v]


def _tabela(tipo, semente, n=100, m=6):
    r = np.random.default_rng(semente).normal(size=(n, m)) * 1e3
    r[3, 2] = -0.0
    return tb.compactar({f"b{i}": tuple(tipo(x) for x in linha) for i, linha in enumerate(r)})


@pytest.mark.parametrize("tipo", [float, np.float64])
def test_combinar_e_a_soma_tupla_a_tupla(tipo):
    pares = [(1.0, _tabela(tipo, 1)), (0.1, _tabela(tipo, 2)), (-1.7, _tabela(tipo, 3))]
    soma = tb.combinar(pares)
    assert list(soma) == list(pares[0][1])
    for k in soma:
        v = tuple(pares[0][0] * x for x in pares[0][1][k])
        for c, t in pares[1:]:
            v = tuple(x + c * y for x, y in zip(v, t[k]))
        assert _bytes(soma[k]) == _bytes(v)
    assert _bytes(tb.coluna(soma, 2)) == _bytes([v[2] for v in soma.values()])
    chaves = ["b7", "b3", "b99"]
    for lido, j in zip(tb.colunas_de(soma, chaves, (4, 1)), (4, 1)):
        assert _bytes(lido) == _bytes([soma[c][j] for c in chaves]) == _bytes(tb.colunas_de(dict(soma), chaves, (j,))[0])


def test_combinar_recusa_o_que_nao_e_a_mesma_tabela():
    a, b = _tabela(np.float64, 1), _tabela(np.float64, 2)
    outra_ordem = tb.compactar(dict(reversed(list(b.items()))))
    assert tb.combinar([(1.0, a), (1.0, outra_ordem)]) is None
    assert tb.combinar([(1.0, a), (1.0, _tabela(np.float64, 2, n=99))]) is None
    assert tb.combinar([(1.0, a), (1.0, _tabela(float, 2))]) is None
    assert tb.combinar([(1, a), (1.0, b)]) is None and tb.combinar([(1.0, dict(a)), (1.0, b)]) is None


def test_compactar_so_guarda_linhas_do_mesmo_tipo_e_tamanho():
    d = {i: (1.0, 2.0) for i in range(100)}
    assert type(tb.compactar(dict(d))) is tb.Tabela
    for ruim in ((1.0, 2), (1.0, np.float64(2.0)), (1.0,), [1.0, 2.0]):
        x = {**d, 50: ruim}
        assert tb.compactar(x) is x


@pytest.fixture(scope="module")
def pilar():
    p = _pilar_isolado()
    b = p.barras[0]
    p = ct.com_hash(replace(
        p, casos=(ct.CasoAnalise("G", "ELS", "teste"), ct.CasoAnalise("Q", "ELS", "teste"), ct.CasoAnalise("M", "ELS", "teste")),
        cargas=(ct.CargaBarra("Q1", "G", b.id, (0.1, 2.0, -1.0), (), (0.0, 1.2)),
                ct.CargaBarra("Q2", "Q", b.id, (0.5, -3.0, 0.7), (), (0.8, 2.6))),
        cargas_concentradas=(ct.CargaConcentrada("P1", "Q", b.id, 1.7, (0.0, 10.0, 4.0), (0.0, 0.0, 0.0), ()),
                             ct.CargaConcentrada("M1", "M", b.id, 1.0, (0.0, 0.0, 0.0), (1.0, 0.3, 0.2), ()))))
    return p, cm.resolver_casos(p)


def _com_tipo(r, tipo):
    return replace(r, locais={k: tuple(tipo(x) for x in v) for k, v in r.locais.items()})


@pytest.mark.parametrize("tipo", [float, np.float64])
def test_deslocamentos_das_estacoes_um_a_um(pilar, tipo):
    snap, res = pilar
    ests = [e for b in snap.barras for e in cm.estacoes(snap, b.id, 7)][::-1]
    ests += ests[:2]
    for caso in ("G", "Q"):
        r = _com_tipo(res[caso], tipo)
        lidos = cm.deslocamentos_das_estacoes(snap, r, ests)
        assert [_bytes(v) for v in lidos] == [_bytes(cm.deslocamento_na_estacao(snap, r, e)) for e in ests]
    assert not cm._indice(snap).get("estacoes_desl")            # nada guardado por estações que não voltam
    with pytest.raises(ValueError, match="S4-FLECHA-MOMENTO"):
        cm.deslocamentos_das_estacoes(snap, _com_tipo(res["M"], tipo), ests)


@pytest.mark.parametrize("componente", range(6))
def test_esforco_nas_combinacoes_e_a_soma_do_python(pilar, componente):
    snap, res = pilar
    grupos = [(b.id, cm.estacoes(snap, b.id, 7)) for b in snap.barras]
    combinacoes = []
    for parcelas in ((("G", 1.4), ("Q", 0.7), ("M", -1.4)), (("Q", 1),), (("G", np.float64(0.1)), ("M", 0.2)), ()):
        c = object.__new__(cm.CombinacaoAnalise)
        object.__setattr__(c, "parcelas", parcelas)
        combinacoes.append(c)
    lidos = cm.esforco_nas_combinacoes(snap, res, combinacoes, grupos, componente)
    for c, linha in zip(combinacoes, lidos):
        um = [sum(f * float(cm.esforcos_na_estacao(snap, res[caso], e)[componente]) for caso, f in c.parcelas)
              for _b, ests in grupos for e in ests]
        assert [struct.pack("<d", x) for x in linha] == [struct.pack("<d", x) for x in um]


def test_pontos_da_barra_um_a_um(pilar):
    snap, _res = pilar
    for b in snap.barras:
        ests = cm.estacoes(snap, b.id, 7)
        assert [_bytes(p) for p in cm.pontos_da_barra(snap, b.id, ests)] == [_bytes(cm.ponto_da_estacao(snap, e)) for e in ests]
