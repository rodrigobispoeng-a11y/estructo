"""PG.80: `dados_dos_elementos` faz em lote os elementos que não estão na memória; cada um tem de sair igual, bit a bit, ao
da conta um a um (`_Dados(el, nos, _Rigidez(el, nos))`, o oráculo), com elementos comuns, com GL liberado, mola, P-Δ,
carga concentrada, engastamento e deformação imposta, e repetidos."""
import random

import numpy as np
import pytest

from estructo.analitico.solver import nucleo as nu


@pytest.fixture(autouse=True)
def memorias_vazias(monkeypatch):
    monkeypatch.setattr(nu, "_MEMORIA_ELEMENTOS", {})
    monkeypatch.setattr(nu, "_MEMORIA_RIGIDEZ", {})


def _elementos(rnd, n, especiais=True):
    nos = [(rnd.uniform(0, 20), rnd.uniform(0, 20), rnd.choice([0.0, 3.0])) for _ in range(30)]
    els = []
    for k in range(n):
        i, j = rnd.sample(range(30), 2)
        kw = {}
        if rnd.random() < 0.8:
            kw["q"] = tuple(rnd.choice([0.0, rnd.uniform(-30, 30)]) for _ in range(3))
        if rnd.random() < 0.3:
            kw["offset_i"] = (rnd.uniform(-0.2, 0.2), 0.1, 0.0)
        if especiais:
            extra = rnd.randrange(12)
            if extra == 0:
                kw["lib_i"] = (False, False, False, False, True, False)
            elif extra == 1:
                kw["pontuais"] = ((0.3, (1.0, 0.0, -20.0), (0.0, 2.0, 0.0)),)
            elif extra == 2:
                kw["engaste"] = (1.0, -5.0, 0.0)
            elif extra == 3:
                kw["engaste"], kw["engaste_j"] = (1.0, -5.0, 0.0), (0.0, 3.0, 1.0)
            elif extra == 4:
                kw["imposta"] = (1e-4, (0.0, 2e-4, 0.0))
            elif extra == 5:
                kw["n_geo"] = -300.0
            elif extra == 6:
                kw["mola_giro"] = (5000.0, 0.0)
            elif extra == 7:
                kw["molas_ponta"] = ((5, 800.0),)
        els.append(nu.Elemento(i, j, 2.5e7, 1.0e7, rnd.uniform(0.01, 0.3), rnd.uniform(1e-4, 1e-2), rnd.uniform(1e-4, 1e-2),
                               rnd.uniform(1e-5, 1e-3), **kw))
    return nos, els


def _bits(d):
    g = d.globais()
    listas = [d.L, d.rot, d.t, d.gl, d.k, d.c, d.m, d.kc, d.f, d.fc, d.rigidez.kg, d.rigidez.kx, d.rigidez.e, g[0], g[1],
              d.locais(np.arange(12) * 1e-3)]
    return [(np.asarray(v).dtype.str, np.asarray(v).shape, np.asarray(v).tobytes()) for v in listas]


@pytest.mark.parametrize("semente,n", [(1, 16), (2, 60), (3, 400), (4, 5)])
def test_o_lote_da_os_mesmos_bits_do_um_a_um(semente, n, monkeypatch):
    monkeypatch.setattr(nu, "LOTE_DOS_DADOS", 37)                       # vários lotes, o último incompleto
    nos, els = _elementos(random.Random(semente), n)
    els += els[: n // 3]                                                # repetidos no mesmo problema
    dados = nu.dados_dos_elementos(nu.Problema(nos=nos, elementos=els))
    assert len(dados) == len(els)
    for el, d in zip(els, dados):
        assert _bits(d) == _bits(nu._Dados(el, nos, nu._Rigidez(el, nos)))
    assert all(dados[n + k] is dados[k] for k in range(n // 3))          # o repetido é o mesmo objeto


def test_o_lote_usa_e_enche_as_memorias():
    nos, els = _elementos(random.Random(9), 80, especiais=False)
    p = nu.Problema(nos=nos, elementos=els)
    primeira = nu.dados_dos_elementos(p)
    assert len(nu._MEMORIA_ELEMENTOS) == len(nu._MEMORIA_RIGIDEZ) == 80
    assert all(a is b for a, b in zip(primeira, nu.dados_dos_elementos(p)))
    # só a carga muda: a rigidez guardada é a mesma, e a carga nova sai igual à do um a um
    from dataclasses import replace
    outros = [replace(el, q=(0.0, 0.0, -7.0)) for el in els]
    for el, antes, d in zip(outros, primeira, nu.dados_dos_elementos(nu.Problema(nos=nos, elementos=outros))):
        assert d.rigidez is antes.rigidez and _bits(d) == _bits(nu._Dados(el, nos, nu._Rigidez(el, nos)))


def test_a_memoria_cheia_no_meio_do_lote_nao_perde_elemento(monkeypatch):
    monkeypatch.setattr(nu, "MEMORIA_ELEMENTOS_MAX", 10)
    nos, els = _elementos(random.Random(10), 50)
    dados = nu.dados_dos_elementos(nu.Problema(nos=nos, elementos=els))
    assert [_bits(d) for d in dados] == [_bits(nu._Dados(el, nos, nu._Rigidez(el, nos))) for el in els]
    assert len(nu._MEMORIA_ELEMENTOS) <= 10


def test_matrizes_do_lote_sao_copias():
    """Uma barra guardada não segura as pilhas de todas."""
    nos, els = _elementos(random.Random(11), 40, especiais=False)
    d = nu.dados_dos_elementos(nu.Problema(nos=nos, elementos=els))[0]
    assert all(v.base is None for v in (d.rot, d.t, d.gl, d.k, d.rigidez.kg, d.f, d.globais()[1]))
    assert not d.f.flags.writeable
