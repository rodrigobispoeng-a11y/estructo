"""VI.11z9 (D-2332, 15/12/2026): carga da laje treliçada na grelha pela largura da seção de cada barra, com um fator
único por laje, como o FOR*M.GRE do TQS V26.

Medido no FOR0004M.GRE da obra-padrão (Piso 2, L1 e L2, acidental 1,5 kN/m² = 0,153 tf/m²; dados só no material
privado): a vigota (T de mesa 0,42) leva 0,066 tf/m e a faixa maciça de borda 0,16 × 0,16 leva 0,025 (0,024 numa
delas) = 0,066·0,16/0,42 = 0,0251; a transversal de borda de 0,025 leva 0,003–0,004. O Estructo dava à faixa a largura
tributária até a vigota vizinha (0,042–0,046 tf/m, +70 % a +85 %).

Oráculo à mão no caso do `test_grelha_bordas_s5d5` (treliçada 3,00 × 2,40, vigas 20 × 50, faces x = 0,10 e 2,90,
y = 0,10 e 2,30; fileiras deslocadas para começar em 0,33: faixa de borda de 0,23 em duas linhas de 0,115, em
y = 0,1575 e 0,2725; transversal de borda em x = 2,70, b = 0,40; vigotas T de mesa 0,42):
- q da faixa / q da vigota = 0,115/0,42 = 0,27381; q da transversal / q da vigota = 0,40/0,42 = 0,95238;
- soma das cargas das barras = p·A (o fator único fecha a área; área nos eixos, A = 3,00·2,40 = 7,20 m²).
"""
import math

import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_bordas_s5d5 import FILEIRAS, _trelicada

P = 2.0       # kN/m², carga acidental lançada na laje (oráculo: p·A = 2,0·3,0·2,4 = 14,4 kN)

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")


def _carregada(regra_tqs: bool):
    proj, ed, cob, laje = _trelicada([(a + 0.07, b + 0.07) for a, b in FILEIRAS])
    proj.criterios.append(Criterio("cargas_trelicada_pela_malha", regra_tqs, "edifício", ed.id))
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


def test_faixa_e_transversal_pela_largura_da_secao_como_o_tqs():
    s = _carregada(True)
    assert s.erros == []
    vigota = _q(s, "x", 1.125, 1.5)               # vigota entre a 2.ª e a 3.ª fileira (1,08 e 1,17)
    assert _q(s, "x", 0.1575, 1.5) / vigota == pytest.approx(0.115 / 0.42, rel=1e-6)
    assert _q(s, "x", 0.2725, 1.5) / vigota == pytest.approx(0.115 / 0.42, rel=1e-6)
    assert _q(s, "y", 2.7, 1.2) / vigota == pytest.approx(0.40 / 0.42, rel=1e-6)
    assert 0.115 / 0.42 == pytest.approx(0.27381, rel=1e-4)


def test_total_fecha_p_vezes_a_area():
    assert _total(_carregada(True)) == pytest.approx(P * 3.0 * 2.4, rel=1e-9)


def test_criterio_nao_volta_a_largura_tributaria():
    """Com «não» (D-59): a faixa de 0,115 leva mais que 0,115/0,42 da vigota (largura tributária até a vizinha)."""
    s = _carregada(False)
    assert _q(s, "x", 0.2725, 1.5) / _q(s, "x", 1.125, 1.5) > 0.115 / 0.42 * 1.2
    assert _total(s) == pytest.approx(P * 3.0 * 2.4, rel=1e-9)
