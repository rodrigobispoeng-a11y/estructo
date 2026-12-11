"""CA3D.7 (D-784): pé da estaca da cortina no «Ferros em 3D». A armadura para no cobrimento da ponta (D-780) e, no
cone, a barra inclinada é cortada em esquadro: o disco da ponta descia r·sen α abaixo do eixo e o 3D acusava 15 C3 de
44,5 < 45 mm no C12. A ponta recua ao longo da barra o que falta para a borda do disco ficar no cobrimento.

Oráculo à mão (estaca sintética, cm): ø60, L = 1000, c = 4,5, armadura até comp = L − c = 995,5, cone de 100 do raio
r_bar = 22,0 ao r_ponta = 13,0, 6 ø16 (raio envolvente 1,15 · 8 = 9,2 mm, D-150):
- tg α = 9/100 = 0,09; ℓ = √(100² + 9²) = 100,404183; sen α = 0,0896377, cos α = 0,9959744;
- a borda do disco desce r·sen α = 9,2 · 0,0896377 = 0,824667 mm abaixo do eixo; a ponta sobe isso: o recuo ao longo da
  barra é δ = r·sen α / cos α = r·tg α = 9,2 · 0,09 = 0,828 mm;
- ponta da 1ª barra (em −90°): z = −9,955 + 0,000824667 = −9,954175333 m; raio 0,13 + 0,09 · δ/ℓ (m)
  = 0,13 + 0,09 · 0,000828/1,00404183 = 0,130074220 m.
"""
from __future__ import annotations

import math

import pytest

from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc


def _dados(L=1000.0, comp=995.5, cone=100.0) -> dict:
    return {"n_barras": 6, "phi_l": 16.0, "phi_t": 6.3, "r_bar": 22.0, "r_est": 23.115, "r_ponta": 13.0,
            "comp": comp, "arranque": 64.0, "cone": cone, "s": 15.0, "aco": "50A", "n_estribos": 3, "z_cone": [],
            "phi_anel": 8.0, "y_x": [], "x_altura": 40.0, "x_perna": 10.0, "d": 60.0, "L": L, "cobrimento": 4.5}


def test_ponta_recua_r_tg_alfa_a_mao():
    barras, _h, _c = co.barras_estaca(_dados())
    b = next(x for x in barras if x.id == "N2#1")
    assert b.pontos[1] == pytest.approx((0.0, -0.22, -(9.955 - 1.0)), abs=1e-12)
    assert b.pontos[2] == pytest.approx((0.0, -0.130074220, -9.954175333), abs=1e-9)
    recuo = math.dist(b.pontos[2], (0.0, -0.13, -9.955))
    assert recuo == pytest.approx(0.000828, abs=1e-9)


def test_pe_da_estaca_sem_c3():
    barras, hosp, _c = co.barras_estaca(_dados())
    n2 = [x for x in barras if x.marca == 2]
    assert [o for o in oc.cobrimentos(n2, hosp) if o.classe == "C3"] == []


def test_armadura_que_para_acima_nao_se_move():
    """Armadura de 4 m numa estaca de 12 m: a ponta fica no fim do cone, como o detalhe (sem recuo)."""
    barras, _h, _c = co.barras_estaca(_dados(L=1200.0, comp=400.0))
    b = next(x for x in barras if x.id == "N2#1")
    assert b.pontos[2] == pytest.approx((0.0, -0.13, -4.0), abs=1e-12)
