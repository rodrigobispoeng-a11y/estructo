"""VI.11c2f (D-2412, 20/12/2026): carga por área da laje treliçada na grelha com as bordas a 1,01·p·b e as vigotas com o
resto de 1,01·p·A, como a sonda do TQS V25 (D-2361).

Sonda (obra-padrão, Piso 2, G = 10 e Q = 100 tf/m² só na L1 e L2; dados só no material privado): o total de cada laje é
1,01·p·A (A entre as faces das vigas, sem descontar pilares), as vigotas 1,0411·p·b (L1) e 1,0422 (L2) e as faixas e
transversais de borda 1,0078 a 1,0371; com o fator único da D-2332 o Estructo dava 1,0289 e 1,0312 a todas as barras.
Com esta regra, na malha do Estructo: vigotas 1,0419 e 1,0443, bordas 1,01.

Oráculo à mão no caso do `test_grelha_bordas_s5d5` (treliçada 3,00 × 2,40, vigas 20 × 50, faces x = 0,10 e 2,90,
y = 0,10 e 2,30; fileiras deslocadas: faixa de borda de 0,23 em duas linhas de 0,115, em y = 0,1575 e 0,2725;
transversal de borda em x = 2,70, b = 0,40; vigotas T de mesa 0,42), p = 2,0 kN/m²:
- A entre as faces = 2,80 · 2,20 = 6,16 m² → total 1,01 · 2,0 · 6,16 = 12,4432 kN;
- faixa de 0,115: 1,01 · 2,0 · 0,115 = 0,2323 kN/m; transversal de 0,40: 1,01 · 2,0 · 0,40 = 0,808 kN/m;
- vigotas: o resto, com o mesmo q por metro de mesa em todas.
Nesta laje a malha cobre mais que a área (Σ b·L = 1,02·A), o caso da D-2947: aqui o critério dela fica em não, e o oráculo é o
da D-2412 pura; a regra da D-2947 tem o teste dela.
"""
import math

import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_bordas_s5d5 import FILEIRAS, _trelicada

P = 2.0       # kN/m², carga acidental lançada na laje
A = 2.80 * 2.20                      # m², entre as faces das vigas (D-2357)
TOTAL = 1.01 * P * A                 # kN


def _carregada(bordas: bool):
    proj, ed, cob, laje = _trelicada([(a + 0.07, b + 0.07) for a, b in FILEIRAS])
    proj.criterios.append(Criterio("cargas_trelicada_bordas_tqs", bordas, "edifício", ed.id))
    proj.criterios.append(Criterio("cargas_trelicada_vigotas_sem_reduzir_tqs", False, "edifício", ed.id))
    laje.cargas.append(el.CargaAplicada("Variável", P, "acidental"))
    return grelha.carregada(proj, ed, cob.id, 1, 0)


def _q(s, direcao, c, t):
    """q (kN/m) da barra de laje da `direcao` na linha c que passa por t."""
    barras = {b.id: b for b in s.barras}
    k, kt = (1, 0) if direcao == "x" else (0, 1)
    for carga in s.cargas:
        b = barras[carga.barra_id]
        if carga.caso != "Variável" or b.tipo != "grelha_laje":
            continue
        ni, nj = s.no(b.no_i), s.no(b.no_j)
        pa, pb = (ni.x, ni.y), (nj.x, nj.y)
        if abs(pa[k] - pb[k]) < 1e-9 and abs(pa[k] - c) < 1e-6 and min(pa[kt], pb[kt]) < t < max(pa[kt], pb[kt]):
            return -carga.q[2]
    raise AssertionError(f"sem carga na linha {direcao} = {c} em {t}")


def _total(s):
    barras = {b.id: b for b in s.barras}
    tot = 0.0
    for c in s.cargas:
        b = barras[c.barra_id]
        if c.caso == "Variável" and b.tipo == "grelha_laje":
            ni, nj = s.no(b.no_i), s.no(b.no_j)
            tot += -c.q[2] * math.dist((ni.x, ni.y), (nj.x, nj.y))
    return tot


def test_bordas_com_1_01_p_b():
    s = _carregada(True)
    assert s.erros == []
    assert _q(s, "x", 0.1575, 1.5) == pytest.approx(1.01 * P * 0.115, rel=1e-9)
    assert _q(s, "x", 0.2725, 1.5) == pytest.approx(0.2323, rel=1e-9)
    assert _q(s, "y", 2.7, 1.2) == pytest.approx(0.808, rel=1e-9)


def test_vigotas_com_o_resto_e_o_total_1_01_p_a():
    s = _carregada(True)
    assert TOTAL == pytest.approx(12.4432, rel=1e-9)
    assert _total(s) == pytest.approx(TOTAL, rel=1e-9)
    v1, v2 = _q(s, "x", 1.125, 1.5), _q(s, "x", 1.545, 1.5)
    assert v1 == pytest.approx(v2, rel=1e-9)          # o resto, com o mesmo q por metro de mesa


def test_criterio_nao_volta_ao_fator_unico():
    """Com «não» (D-2332): a faixa leva 0,115/0,42 da vigota e o total fecha p·A."""
    s = _carregada(False)
    assert _q(s, "x", 0.2725, 1.5) / _q(s, "x", 1.125, 1.5) == pytest.approx(0.115 / 0.42, rel=1e-6)
    assert _total(s) == pytest.approx(P * A, rel=1e-9)
