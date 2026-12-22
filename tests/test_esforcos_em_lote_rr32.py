"""RR.32 (16/12/2026, desempenho das flechas do processamento global): os esforços e deslocamentos locais dos elementos
sem GL liberado saem em lote (`nucleo._esforcos_dos_elementos`, `np.matmul` das pilhas) e a carga dos elementos entra
na montagem num `add.at` só. Sem oráculo novo: tem de ser o MESMO resultado, bit a bit, do laço elemento a elemento de
antes (que segue com os oráculos dele)."""
from __future__ import annotations

import random

import numpy as np

from estructo.analitico.solver import nucleo as nu


def _laco(dados, u):
    """O laço de antes do RR.32, elemento a elemento."""
    esforcos, locais = [], []
    for d in dados:
        ul = d.locais(u[d.gl])
        locais.append(tuple(ul))
        esforcos.append(tuple(d.k @ ul - d.f))
    return esforcos, locais


def _problema(sorteio: random.Random) -> nu.Problema:
    """Grelha espacial sorteada: nós num plano levemente torto, barras com cargas, offsets, liberações, molas de giro
    e molas em série nas pontas misturadas com barras simples, e alguns apoios."""
    nos = [(x + sorteio.uniform(-0.1, 0.1), y + sorteio.uniform(-0.1, 0.1), sorteio.uniform(-0.05, 0.05))
           for x in range(6) for y in range(5)]
    idx = {(x, y): 5 * x + y for x in range(6) for y in range(5)}
    elementos = []
    for (x, y), i in idx.items():
        for dx, dy in ((1, 0), (0, 1)):
            j = idx.get((x + dx, y + dy))
            if j is None:
                continue
            extra = {}
            tipo = sorteio.random()
            if tipo < 0.15:
                extra["lib_j"] = (False, False, False, False, True, False)
            elif tipo < 0.25:
                extra["mola_giro"] = (sorteio.uniform(1e3, 1e5), 0.0)
            elif tipo < 0.3:
                extra["molas_ponta"] = ((10, sorteio.uniform(1e3, 1e5)),)
            if sorteio.random() < 0.3:
                extra["offset_i"] = (0.0, 0.0, sorteio.uniform(-0.2, 0.2))
            if sorteio.random() < 0.3:
                extra["pontuais"] = ((sorteio.uniform(0.1, 0.8), (0.0, 0.0, -sorteio.uniform(1, 9)), (0.0, 0.0, 0.0)),)
            elementos.append(nu.Elemento(i, j, 2.5e7, 1.0e7, 0.12, sorteio.uniform(1e-4, 4e-3), 9e-4, 4e-4,
                                         q=(0.0, 0.0, -sorteio.uniform(1, 12)), **extra))
    restricoes = {idx[c]: (True,) * 6 for c in ((0, 0), (5, 0), (0, 4), (5, 4), (2, 2))}
    return nu.Problema(nos, elementos, restricoes, {idx[(3, 1)]: (0.0, 0.0, -20.0, 0.0, 0.0, 0.0)})


def test_lote_igual_ao_laco_bit_a_bit():
    sorteio = random.Random(32)
    for _rodada in range(5):
        p = _problema(sorteio)
        dados = nu.dados_dos_elementos(p)
        assert any(len(d.c) for d in dados) and any(not len(d.c) for d in dados)
        u = np.array([sorteio.uniform(-1e-2, 1e-2) for _k in range(6 * len(p.nos))])
        es, locais = nu._esforcos_dos_elementos(dados, u)
        lote = (es, nu._locais_prontos(locais))         # RR.36: os locais do lote viram tuplas ao serem lidos
        laco = _laco(dados, u)
        assert [tuple(map(repr, x)) for x in lote[0]] == [tuple(map(repr, x)) for x in laco[0]]
        assert [tuple(map(repr, x)) for x in lote[1]] == [tuple(map(repr, x)) for x in laco[1]]


def test_resolver_igual_ao_laco_bit_a_bit(monkeypatch):
    """O `resolver` inteiro (montagem com o `add.at` único e a recuperação em lote) contra o mesmo `resolver` com a
    recuperação e a montagem de antes."""
    sorteio = random.Random(320)
    p = _problema(sorteio)
    novo = nu.resolver(p)

    def rigidez_de_antes(prob, dados=None):
        saida = list(original_rigidez(prob, dados))
        F = np.zeros(6 * len(prob.nos))
        for d in saida[1]:
            np.add.at(F, d.gl, d.globais()[1])
        for c in saida[2]:
            np.add.at(F, c.gl, c.t.T @ c.f)
        saida[3] = F
        return tuple(saida)
    original_rigidez = nu._rigidez
    monkeypatch.setattr(nu, "_rigidez", rigidez_de_antes)
    monkeypatch.setattr(nu, "_esforcos_dos_elementos", _laco)
    antes = nu.resolver(p)
    assert repr(novo) == repr(antes)


def test_pilhas_guardadas_com_dados_trocados():
    """As pilhas guardadas entre chamadas: trocando alguns `_Dados` (como a grelha não linear) e alternando duas listas
    com elementos diferentes (as duas passadas do momento imposto), o lote continua igual ao laço."""
    sorteio = random.Random(321)
    p = _problema(sorteio)
    dados = nu.dados_dos_elementos(p)
    u = np.array([sorteio.uniform(-1e-2, 1e-2) for _k in range(6 * len(p.nos))])
    outra = list(dados)
    simples = [k for k, d in enumerate(dados) if not len(d.c)]
    outra[simples[0]] = nu._Dados(nu.Elemento(**{**vars(p.elementos[simples[0]]), "lib_i": (False,) * 4 + (True, False)}),
                                  p.nos)
    for rodada in range(6):
        lista = dados if rodada % 2 else outra
        for k in sorteio.sample(simples[1:], 5):
            el = p.elementos[k]
            lista[k] = nu._Dados(nu.Elemento(**{**vars(el), "iy": el.iy * sorteio.uniform(0.2, 1.0)}), p.nos)
        es, locais = nu._esforcos_dos_elementos(lista, u)
        assert repr((es, nu._locais_prontos(locais))) == repr(_laco(lista, u))
