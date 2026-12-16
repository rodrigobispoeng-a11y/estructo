"""RR.35 (16/12/2026): nas iterações da grelha não linear (flechas), a barra trocada só muda a inércia. Oráculo: as
contas de antes, bit a bit: `_Dados(el, nos, _Rigidez(el, nos))`, `dataclasses.replace` e `fator_branson` sem a
memória do Mr."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from estructo.analitico import els_grelha as eg
from estructo.analitico.solver import nucleo as nu


def _bits(d: nu._Dados):
    kg, fg = d.globais()
    return tuple(np.asarray(x).tobytes() for x in (kg, fg, d.k, d.kc, d.f, d.fc, d.t, d.rot)) + (d.L, tuple(d.gl))


def test_dados_trocando_rigidez_iguais_aos_feitos_do_zero():
    nos = [(0.0, 0.0, 0.0), (3.7, 1.2, 0.0)]
    el = nu.Elemento(0, 1, 2.5e7, 1.0e7, 0.12, 1.6e-3, 9.0e-4, 2.0e-4, q=(0.0, 0.0, -12.0),
                     pontuais=((1.1, (0.0, 0.0, -20.0), (0.0, 3.0, 0.0)),), lib_j=(False,) * 4 + (True, False),
                     engaste=(0.0, 5.0, 0.0), mola_giro=(4.0e4, 0.0))
    d = nu._Dados(el, nos)
    for fator in (0.31, 0.77, 1.0):
        novo = replace(el, iy=el.iy * fator)
        assert _bits(nu.dados_trocando_rigidez(novo, el, d, nos)) == _bits(nu._Dados(novo, nos, nu._Rigidez(novo, nos)))
    # outra carga: refaz tudo (e continua igual à conta do zero)
    outro = replace(el, q=(0.0, 0.0, -3.0), iy=el.iy * 0.5)
    assert _bits(nu.dados_trocando_rigidez(outro, el, d, nos)) == _bits(nu._Dados(outro, nos))


def test_barra_com_fator_igual_ao_replace():
    from estructo.analitico import contrato as ct
    b = ct.BarraAnalitica("b1", "grelha_viga", "n1", "n2", (0.0, 0.0, 1.0), "s", "m", "f", (False,) * 6, (False,) * 6,
                          None, None, None, None, (("ELU", (1.0, 1.0, 1.0, 1.0)), ("ELS", (1.0, 0.8, 1.0, 1.0))),
                          "t", ())
    nova = eg._barra_com_fator(b, {"b1": 0.8}, "ELS", 0.37)
    esperado = replace(b, modificadores=(("ELU", (1.0, 1.0, 1.0, 1.0)), ("ELS", (1.0, 0.8 * 0.37, 1.0, 1.0))))
    assert nova == esperado and nova.__dict__ == esperado.__dict__ and b.modificadores[1][1][1] == 0.8
