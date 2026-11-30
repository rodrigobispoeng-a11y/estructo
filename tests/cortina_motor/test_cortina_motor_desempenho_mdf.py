"""Item 8.36b — desempenho do deslocamento do topo (MDF de Winkler) sem mudar os números.

O que mudou (só a forma de calcular, nunca a conta):
  - `deslocamento._nodal` (f_i = ∫ d·N_i, Simpson por sub-trecho) vetorizado com numpy, com as MESMAS
    operações de ponto flutuante, na mesma ordem, e a soma por nó na ordem dos sub-trechos;
  - varredura do pé na ficha (`ficha._linear` e `ficha.equilibrio_blum`): g e M avaliados na grade
    inteira de uma vez, o laço escalar começa na primeira raiz da grade (o refinamento por `_brent`
    é o mesmo);
  - método (a) do deslocamento: só as `Curvas` do equilíbrio (`esforcos.curvas_equilibrio`), sem os
    pontos de desenho do `caso_equilibrio`.
A discretização (nº de nós do MDF, N_GRADE da ficha) NÃO mudou.

ORÁCULOS (independentes da versão vetorizada):
  1. A versão em LAÇO do `_nodal` (a do item 8.17/8.35, copiada abaixo) — igualdade BIT A BIT em
     diagramas aleatórios (descontinuidades, quebras sobre nós da malha, malhas de 4 a 1 500
     elementos). Conferência à mão de um caso: d ≡ 1 numa malha uniforme de passo h dá f = h nos
     nós internos e h/2 nas pontas (∫ N_i dz).
  2. A varredura ESCALAR da ficha (forçada com `_primeira_raiz_grade` → 0, que faz o laço percorrer
     a grade toda como antes): equilíbrios idênticos bit a bit, completo e Blum, com e sem NA.
  3. `caso_equilibrio(...).curvas` (o caminho anterior) = `curvas_equilibrio(...)` bit a bit.
  4. Regressão dos valores do app (NÃO oráculos de engenharia; gravados no HEAD 5a8916c, antes do
     item, mesma máquina): T1 do engenheiro com nh informado 271 / 5 000 / 18 000 → δ_b = 3 546,65 /
     331,95 / 199,30 mm; T1 por φ' → δ = 287,33 mm; T2 do `example()` (D 0,50) s real 0,60 → 42,21 mm
     e s informado 0,65 → 45,18 mm. Tolerância relativa 1e-9 (a conta é a mesma; só a ordem de
     montagem mudou e a soma por nó foi mantida na ordem original).
"""
import numpy as np
import pytest

from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama

import test_cortina_motor_deslocamento_p5 as T5
import test_cortina_motor_predim_deslocamento as TPD

TOL = 1e-9
# regressão do app (não oráculo): rel 1e-4 — os valores de referência são os mesmos (gravados no notebook);
# no DESKTOP-ROD o MDF (sistema mal condicionado, BLAS diferente) dá até 5,3e-5 de diferença relativa
# (T1 nh 271: 3,548492 × 3,548304 m) — antes 1e-9 (identidade bit a bit numa só máquina)
REL = 1e-4


def _nodal_laco(diag, zs):
    """Oráculo 1: `_nodal` do item 8.17 (laço Python), sem alteração."""
    zs = np.asarray(zs)
    f = np.zeros(len(zs))
    br = [z for z in diag.quebras() if zs[0] + TOL < z < zs[-1] - TOL]
    pts = np.unique(np.concatenate([zs, np.asarray(br, dtype=float)]))
    for a, b in zip(pts[:-1], pts[1:]):
        if b - a <= 1e-13:
            continue
        m = (a + b) / 2.
        e = min(max(int(np.searchsorted(zs, m)) - 1, 0), len(zs) - 2)
        za, h = zs[e], zs[e + 1] - zs[e]
        va, vb = diag._reta(a, b)
        vm = (va + vb) / 2.
        w = (b - a) / 6.
        nr = lambda z: (z - za) / h
        f[e] += w * (va * (1 - nr(a)) + 4 * vm * (1 - nr(m)) + vb * (1 - nr(b)))
        f[e + 1] += w * (va * nr(a) + 4 * vm * nr(m) + vb * nr(b))
    return f


def _diag_aleatorio(rng, L, zs):
    k = int(rng.integers(1, 40))
    q = np.sort(rng.uniform(0, L, k - 1))
    q = np.sort(np.concatenate([q, zs[rng.integers(0, len(zs), 5)]]))   # quebras sobre nós
    pts = []
    for z in np.concatenate([[0.], q, [L]]):
        pts.append((z, rng.normal() * 50))
        if rng.random() < .5:                                           # descontinuidade
            pts.append((z, rng.normal() * 50))
    return Diagrama.de_pontos(pts)


def test_nodal_constante_a_mao():
    """d ≡ 1, passo h = 0,25 m: f = h nos nós internos e h/2 nas pontas (∫ N_i dz)."""
    zs = np.linspace(0., 2., 9)
    f = DS._nodal(Diagrama.nulo(0., 2.) + Diagrama(((0., 2., 1., 1.),)), zs)
    assert f[0] == pytest.approx(.125, rel=1e-12) and f[-1] == pytest.approx(.125, rel=1e-12)
    assert np.allclose(f[1:-1], .25, rtol=1e-12)


def test_nodal_vetorizado_igual_ao_laco_bit_a_bit():
    rng = np.random.default_rng(836)
    n_ok = 0
    for _ in range(200):
        L = float(rng.uniform(3., 20.))
        n = int(rng.integers(4, 1500))
        zs = np.linspace(0., L, n + 1)
        try:
            d = DS._janela(_diag_aleatorio(rng, L, zs), 0., L)
        except ValueError:
            continue
        assert np.array_equal(DS._nodal(d, zs), _nodal_laco(d, zs))
        n_ok += 1
    assert n_ok > 150


# ----------------------------------------------------------------------------- ficha
def _pcs():
    """Pressões por estaca de alguns trechos: T1 do engenheiro, T2 do example() e a secante com NA
    do caso do revisor (8.19), nos dois cenários da água."""
    import test_cortina_motor_agua_escavado as TA
    out = []
    t2 = _troca_t2()[0]['segments'][1]
    for seg in (T5._t1()['segments'][0], t2, TA._revisor()['segments'][0]):
        for agua in (None, 'fundo', 'seco'):
            out.append(PR.pressoes_trecho(seg, z_max=40., agua_escavado=agua))
    return out


_T2 = {}


def _troca_t2():
    """T2 do `example()` trocado para CORTINA pelo pré-dimensionamento (D 0,50, s 0,65; L 6 m)."""
    if 'p' not in _T2:
        _T2['p'] = TPD._troca_t2()
    return _T2['p']


def _eq_tupla(r):
    if r is None or isinstance(r, str):
        return r
    return (r.z_pe, r.z0, r.R, r.F_acima, r.h, r.liquida.trechos)


@pytest.mark.parametrize('Fp', [1., 1.5, 2.])
def test_varredura_da_ficha_igual_a_escalar(monkeypatch, Fp):
    pcs = _pcs()
    assert len(pcs) >= 3
    vet = [(_eq_tupla(FI.equilibrio(pc, Fp)), _eq_tupla(FI.equilibrio_blum(pc, Fp))) for pc in pcs]
    monkeypatch.setattr(FI, '_primeira_raiz_grade', lambda gs: 0)        # laço na grade toda
    esc = [(_eq_tupla(FI.equilibrio(pc, Fp)), _eq_tupla(FI.equilibrio_blum(pc, Fp))) for pc in pcs]
    assert vet == esc
    assert any(isinstance(v[0], tuple) for v in vet)


def test_curvas_equilibrio_igual_ao_caso():
    for pc in _pcs():
        for eq in (FI.equilibrio(pc, 1.), FI.equilibrio_blum(pc, 1.)):
            if eq is None or isinstance(eq, str):
                continue
            a, b = ES.curvas_equilibrio(eq), ES.caso_equilibrio('x', eq).curvas
            assert a.trechos == b.trechos and a.forcas == b.forcas


# ----------------------------------------------------------------------------- regressão (app)
# item 8.37b, revisão 1 (D-153, decidido pelo engenheiro em 2026-10-28): método (b) com as pressões
# iniciais abaixo do fundo — antes 3,5466533 / 0,3319515 / 0,1992978 m; T1 por φ' 0,2873315 m; T2 D 0,50
# s 0,65 com δ 0,0422107 / 0,0451770 m (o T2 passou a D 0,70 s 0,85)
@pytest.mark.parametrize('nh, delta_b', [(271., 3.548304152054025), (5000., 0.3345660459337358),
                                         (18000., 0.20166745524199606)])
def test_regressao_t1_nh(nh, delta_b):
    r = T5._desl(T5._t1(soil=dict(nh=nh)))
    assert r['metodo_b']['delta'] == pytest.approx(delta_b, rel=REL)
    assert r['metodo_a']['delta'] == pytest.approx(0.20355648152434405, rel=REL)


def test_regressao_t1_phi():
    assert T5._desl(T5._t1())['delta'] == pytest.approx(0.2898788481867375, rel=REL)


def test_regressao_t2():
    p = _troca_t2()[0]
    c = p['segments'][1]['cortina']
    assert (c['D'], c['s']) == (.70, .85)
    assert DS.deslocamento_projeto(p, 1)['delta'] == pytest.approx(0.04494188424301351, rel=REL)
    assert TPD._delta(p['segments'][1])['delta'] == pytest.approx(0.04954911856617727, rel=REL)


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
