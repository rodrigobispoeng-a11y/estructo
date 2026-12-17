"""RR.40 (17/12/2026, flechas do processamento global): nas pilhas guardadas dos esforços em lote (`nucleo._pilhas`),
o elemento trocado só na rigidez (`dados_trocando_rigidez`, os mesmos t, f e GL) copia só a linha da rigidez. Sem
oráculo novo: o lote tem de sair igual, bit a bit, ao laço por elemento (`test_esforcos_em_lote_rr32._laco`)."""
from __future__ import annotations

import random
from dataclasses import replace

import numpy as np

from estructo.analitico.solver import nucleo as nu

from test_esforcos_em_lote_rr32 import _laco, _problema


def test_trocados_so_na_rigidez_iguais_ao_laco():
    sorteio = random.Random(40)
    p = _problema(sorteio)
    dados = nu.dados_dos_elementos(p)
    elementos = list(p.elementos)
    u = np.array([sorteio.uniform(-1e-2, 1e-2) for _k in range(6 * len(p.nos))])
    simples = [k for k, d in enumerate(dados) if not len(d.c)]
    for _rodada in range(6):
        for k in sorteio.sample(simples, 6):
            el = replace(elementos[k], iy=elementos[k].iy * sorteio.uniform(0.2, 1.0))
            novo = nu.dados_trocando_rigidez(el, elementos[k], dados[k], p.nos)
            assert novo.t is dados[k].t and novo.f is dados[k].f and novo.gl is dados[k].gl
            dados[k], elementos[k] = novo, el
        es, locais = nu._esforcos_dos_elementos(dados, u)
        assert repr((list(es), nu._locais_prontos(locais))) == repr(_laco(dados, u))


def _bytes(d: nu._Dados) -> tuple:
    rg = d.rigidez
    return tuple(np.ascontiguousarray(x).tobytes() for x in (d.k, d.kc, d.f, d.fc, rg.kx, rg.kg, rg.e, rg.c, rg.m))


def test_rigidez_so_iy_igual_a_conta_inteira():
    """O atalho `_rigidez_so_iy` dá os mesmos `_Dados(el, nos, _Rigidez(el, nos))`, bit a bit; com outra mudança que
    não a Iy (ou com GL liberado ou mola) cai na conta inteira."""
    sorteio = random.Random(41)
    p = _problema(sorteio)
    dados = nu.dados_dos_elementos(p)
    usados = 0
    for k, el0 in enumerate(p.elementos):
        for mudanca in ({"iy": el0.iy * sorteio.uniform(0.2, 1.0)}, {"iz": el0.iz * 0.5}, {"a": el0.a * 0.7}):
            el = replace(el0, **mudanca)
            novo = nu.dados_trocando_rigidez(el, el0, dados[k], p.nos)
            assert _bytes(novo) == _bytes(nu._Dados(el, p.nos, nu._Rigidez(el, p.nos)))
            atalho = nu._rigidez_so_iy(el, el0, dados[k].rigidez)
            if "iy" in mudanca and not len(dados[k].c) and dados[k].rigidez.kx is dados[k].rigidez.k:
                assert atalho is not None
                usados += 1
            elif "iy" not in mudanca:
                assert atalho is None
    assert usados > 5
