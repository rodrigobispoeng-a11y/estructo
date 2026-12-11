"""PG.37 (11/12/2026): método geral do lance (λ > 90, D-1842) sem refazer a mesma conta da seção. Oráculo: a conta de
antes (`LeiSecao2D._curvatura` sem a memória e a tangente pela `esforcos` no plano final; a barra inteira com a
memória desligada), comparada bit a bit."""
from __future__ import annotations

import numpy as np

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto


def _secao():
    return SecaoConcreto.retangular(Concreto(30), 0.19, 0.40,
                                    [Barra(x, y, 12.5) for x in (-0.06, 0.06) for y in (-0.16, 0.0, 0.16)])


def _igual(a, b):
    if a is None or b is None:
        return a is b
    (fa, ka, pa), (fb, kb, pb) = a, b
    return fa.tobytes() == fb.tobytes() and ka.tobytes() == kb.tobytes() and pa == pb


def test_newton_devolve_a_tangente_do_plano_final():
    from estructo.concreto.secao.equilibrio import _escala, _newton, _rigidez_inicial
    from estructo.concreto.secao.integracao import PlanoDeformacao, esforcos
    s = _secao()
    fn, fm = _escala(s)
    args = (s, np.array([500.0, 20.0, -8.0]), np.array([1e-3, 1e-3, -1e-3]), np.array([1 / fn, 1 / fm, 1 / fm]),
            1e-9 * _rigidez_inicial(s), 1e-11, 40)
    x, ok, it, norma, k = _newton(*args, tangente=True)
    x0, ok0, it0, norma0 = _newton(*args)
    assert ok and ok0 and x.tobytes() == x0.tobytes() and (it, norma) == (it0, norma0)
    assert k.tobytes() == esforcos(s, PlanoDeformacao(*x)).tangente.tobytes()


def test_curvatura_com_memoria_igual_a_sem():
    from estructo.pilares.metodo_geral_obliquo import LeiSecao2D
    lei = LeiSecao2D(_secao(), 600.0, 1.1, 0.8)
    pontos = [(0.0, 0.0, None), (-0.0, 0.0, None), (25.0, -5.0, None)]
    r0 = lei.curvatura(25.0, -5.0)
    pontos += [(26.0, -5.5, r0[2]), (26.0, -5.5, r0[2]), (500.0, 300.0, r0[2])]
    for mx, my, ini in pontos:
        novo = LeiSecao2D(_secao(), 600.0, 1.1, 0.8)          # sem memória: a conta de antes, do zero
        antes = novo._curvatura(mx, my, ini)
        if ini is not None and antes is not None:          # a tangente pela `esforcos` no plano final, como antes
            from estructo.concreto.secao.integracao import esforcos
            k = esforcos(novo.seg, antes[2]).tangente
            flex = np.linalg.inv(k)[1:, 1:] / 1.1
            assert flex.tobytes() == antes[1].tobytes()
        assert _igual(lei.curvatura(mx, my, ini), antes)
    assert lei.curvatura(0.0, 0.0) is lei.curvatura(0.0, 0.0)            # a mesma conta sai da memória
    assert lei.curvatura(-0.0, 0.0) is not lei.curvatura(0.0, 0.0)       # o sinal do zero entra na chave


def test_barra_igual_sem_a_memoria(monkeypatch):
    from estructo.pilares import metodo_geral_obliquo as mgo
    kw = {"n": 400.0, "comprimento": 5.0, "mx_base": 6.0, "mx_topo": -3.0, "my_base": 2.0, "my_topo": 2.0, "n_elementos": 8, "passos": 5,
              "tol": 1e-8}
    com = mgo.analisar_barra_obliqua(mgo.LeiSecao2D(_secao(), 400.0, 1.1, 0.8), **kw)
    monkeypatch.setattr(mgo.LeiSecao2D, "curvatura", lambda self, mx, my, inicial=None: self._curvatura(mx, my, inicial))
    sem = mgo.analisar_barra_obliqua(mgo.LeiSecao2D(_secao(), 400.0, 1.1, 0.8), **kw)
    for campo in ("x", "v", "w", "mx", "my", "phi_x", "phi_y"):
        assert getattr(com, campo).tobytes() == getattr(sem, campo).tobytes()
    assert com.i_max == sem.i_max and com.m_max == sem.m_max
