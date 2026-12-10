"""VI.1 (ADR-0016): superelemento da grelha da laje por condensação estática dos nós internos.

Oráculos independentes:
1. Cálculo manual: viga em balanço de comprimento 2L dividida em 2 barras; condensado o nó do meio, a rigidez da ponta
   livre ao deslocamento vertical é 3EI/(2L)³ e ao giro EI/(2L) (Timoshenko & Gere, *Mechanics of Materials*, flecha
   P·ℓ³/3EI e giro M·ℓ/EI do balanço). Com a carga q no trecho, a flecha da ponta é q·ℓ⁴/8EI.
2. Redução de Guyan (Guyan, AIAA J. 3(2), 1965; Soriano, *Análise de Estruturas*, cap. 5): sem massa, a condensação
   estática é exata, e os deslocamentos dos nós de ligação e dos internos (recuperados) são os do modelo completo.
   Conferido num pórtico com laje MACIÇA (malha densa de barras iguais) e com laje NERVURADA (nervuras em T a cada
   intereixo, vigas de borda), carga vertical e horizontal.
"""
from __future__ import annotations

import numpy as np
import pytest

from estructo.analitico.solver.nucleo import Elemento, Ligacao, Problema, resolver
from estructo.analitico.solver.superelemento import condensar, recuperar

E = 2.5e7          # kN/m²
G = E / 2.4


def _barra(i, j, b, h, q=(0.0, 0.0, 0.0), v_ref=(0.0, 0.0, 1.0)):
    a = b * h
    iy = b * h ** 3 / 12.0
    iz = h * b ** 3 / 12.0
    jt = min(b, h) ** 3 * max(b, h) / 3.0
    return Elemento(i, j, E, G, a, iy, iz, jt, v_ref=v_ref, q=q)


def test_balanco_condensado_tem_a_rigidez_da_barra_inteira():
    ell = 3.0
    b, h = 0.2, 0.5
    q = -10.0
    sub = Problema(nos=[(0.0, 0.0, 0.0), (ell, 0.0, 0.0), (2 * ell, 0.0, 0.0)],
                   elementos=[_barra(0, 1, b, h, q=(0, 0, q)), _barra(1, 2, b, h, q=(0, 0, q))],
                   restricoes={0: (True,) * 6})
    se = condensar(sub, ligacao=[2])
    k = se.k
    ei = E * b * h ** 3 / 12.0
    L = 2 * ell
    # UZ da ponta com o giro RY livre: k_uz − k_uz,ry²/k_ry = 3EI/L³ (balanço)
    kuz = k[2, 2] - k[2, 4] ** 2 / k[4, 4]
    assert kuz == pytest.approx(3 * ei / L ** 3, rel=1e-10)
    # giro RY com UZ livre: EI/L
    kry = k[4, 4] - k[2, 4] ** 2 / k[2, 2]
    assert kry == pytest.approx(ei / L, rel=1e-10)
    # carga q: flecha q·L⁴/8EI na ponta (balanço no condensado sozinho)
    glob = Problema(nos=[(2 * ell, 0.0, 0.0)], elementos=[], restricoes={0: (True, True, False, True, False, True)})
    glob.superelementos.append(se.no_global([0]))
    r = resolver(glob)
    assert r.deslocamentos[0][2] == pytest.approx(q * L ** 4 / (8 * ei), rel=1e-10)
    # nó interno recuperado: flecha do balanço em x = ℓ, q·x²(6L² − 4Lx + x²)/24EI
    ui = recuperar(se, np.array(r.deslocamentos[0]))
    x = ell
    assert ui[1][2] == pytest.approx(q * x ** 2 * (6 * L ** 2 - 4 * L * x + x ** 2) / (24 * ei), rel=1e-10)


def _laje(nx, ny, lx, ly, secao_x, secao_y, q):
    """Malha de barras da laje no plano z = 3: nós (i, j), barras em x e em y; seção e carga por linha."""
    nos = [(lx * i / nx, ly * j / ny, 3.0) for j in range(ny + 1) for i in range(nx + 1)]
    idx = lambda i, j: j * (nx + 1) + i
    els = []
    for j in range(ny + 1):
        for i in range(nx):
            s = secao_x(j)
            if s:
                els.append(_barra(idx(i, j), idx(i + 1, j), *s, q=(0, 0, q * (1.0 if s[1] > 0.2 else 0.5))))
    for i in range(nx + 1):
        for j in range(ny):
            s = secao_y(i)
            if s:
                els.append(_barra(idx(i, j), idx(i, j + 1), *s, q=(0, 0, q * 0.5)))
    cantos = [idx(0, 0), idx(nx, 0), idx(0, ny), idx(nx, ny)]
    return nos, els, cantos


def _portico(nos_laje, els_laje, cantos, vento):
    """Laje + 4 pilares de 3 m engastados no chão + diafragma rígido (mestre no 1.º canto)."""
    nos = list(nos_laje)
    els = list(els_laje)
    pes = []
    for c in cantos:
        x, y, _z = nos_laje[c]
        nos.append((x, y, 0.0))
        pe = len(nos) - 1
        pes.append(pe)
        els.append(_barra(pe, c, 0.2, 0.4, v_ref=(1.0, 0.0, 0.0)))
    restr = {pe: (True,) * 6 for pe in pes}
    mestre = cantos[0]
    lig = [Ligacao(mestre, k, (True, True, False, False, False, True)) for k in range(len(nos_laje)) if k != mestre]
    return Problema(nos=nos, elementos=els, restricoes=restr, cargas={cantos[3]: (vento, 0.0, 0.0, 0, 0, 0)},
                    ligacoes=lig), pes


def _comparar(nos_laje, els_laje, cantos):
    completo, pes = _portico(nos_laje, els_laje, cantos, vento=12.0)
    rc = resolver(completo)
    # condensado: a laje sozinha (com o diafragma dela) vira superelemento nos 4 cantos
    mestre = cantos[0]
    # os nós internos seguem o mestre pelo diafragma dentro do superelemento; entre os cantos, o diafragma fica no
    # pórtico (nó de ligação não pode ser escravo dentro do superelemento)
    sub = Problema(nos=list(nos_laje), elementos=list(els_laje),
                   ligacoes=[Ligacao(mestre, k, (True, True, False, False, False, True))
                             for k in range(len(nos_laje)) if k not in cantos])
    se = condensar(sub, ligacao=cantos)
    nos_g = [nos_laje[c] for c in cantos]
    els_g, restr = [], {}
    for k, c in enumerate(cantos):
        x, y, _z = nos_laje[c]
        nos_g.append((x, y, 0.0))
        els_g.append(_barra(len(nos_g) - 1, k, 0.2, 0.4, v_ref=(1.0, 0.0, 0.0)))
        restr[len(nos_g) - 1] = (True,) * 6
    glob = Problema(nos=nos_g, elementos=els_g, restricoes=restr, cargas={3: (12.0, 0.0, 0.0, 0, 0, 0)},
                    ligacoes=[Ligacao(0, k, (True, True, False, False, False, True)) for k in (1, 2, 3)])
    glob.superelementos.append(se.no_global([0, 1, 2, 3]))
    rg = resolver(glob)
    ub = np.array([rg.deslocamentos[k] for k in range(4)]).ravel()
    for k, c in enumerate(cantos):
        assert np.allclose(rg.deslocamentos[k], rc.deslocamentos[c], rtol=1e-8, atol=1e-12)
    internos = recuperar(se, ub)
    for no, u in internos.items():
        assert np.allclose(u, rc.deslocamentos[no], rtol=1e-8, atol=1e-12), no
    # reações dos pés iguais
    for k, pe in enumerate(pes):
        assert np.allclose(rg.reacoes[4 + k], rc.reacoes[pe], rtol=1e-8, atol=1e-8)
    return rc


def test_laje_macica_condensada_igual_ao_modelo_completo():
    # maciça h = 12 cm: faixas de 0,5 m em toda linha da malha (5 × 4 m, malha 10 × 8)
    rc = _comparar(*_laje(10, 8, 5.0, 4.0, lambda j: (0.5, 0.12), lambda i: (0.5, 0.12), q=-5.0))
    assert min(u[2] for u in rc.deslocamentos) < 0.0


def test_laje_nervurada_condensada_igual_ao_modelo_completo():
    # nervurada: nervuras (bw 0,10 × h 0,25) a cada 2 linhas; nas outras, só capa (b 0,5 × 0,05); bordas com viga
    def sx(j):
        if j in (0, 8):
            return (0.2, 0.5)
        return (0.10, 0.25) if j % 2 == 0 else (0.5, 0.05)

    def sy(i):
        if i in (0, 10):
            return (0.2, 0.5)
        return (0.10, 0.25) if i % 2 == 0 else (0.5, 0.05)

    _comparar(*_laje(10, 8, 5.0, 4.0, sx, sy, q=-4.0))
