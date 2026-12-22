"""VI.11d3c5 (D-2455, 22/12/2026): o PESO PRÓPRIO da laje maciça também vai à grelha na área entre as faces das vigas,
sem descontar os cantos dos pilares, como as outras cargas por área (D-2357). Medido no TQS V25 (EST-OP-CARGAS-16B,
Tipo 1, 8 lajes de 12 cm): o FOR0005M.GRE leva 806,54 kN de PP nas barras de laje = γ·h·273,78 m² (8 × 34,2225, a
«Área onde foi distribuída carga» do Tipo 1.LST) mais as 3 casas; com a área de carga (272,75 m², cantos dos pilares
fora) daria 802,43. Era o −0,3 % do PP no equilíbrio do pórtico (−63 de −73 kN; os outros −10 kN são o «−.188» que o
TQS grava no PP das vigas 15 × 50, 0,1875 tf/m).

Oráculo à mão (o caso de tests/test_cargas_area_entre_faces.py): laje de 4,00 × 5,00 m nos eixos, h = 0,12 m, vigas
20 × 50 nos quatro lados, pilares 40 × 40 nos cantos; γ = 25 kN/m³ (padrão do Estructo; o modelo do TQS leva 2,5 tf/m³).
- Entre as faces das vigas: 3,80 × 4,80 = 18,24 m² → PP na grelha = 25 · 0,12 · 18,24 = 54,72 kN.
- Menos os cantos dos pilares (4 × 0,10 × 0,10): 18,20 m² → 54,60 kN (somatório; e a grelha com o critério «não»).
"""
import math

import pytest

from estructo.analitico import grelha
from estructo.cargas import somatorios as som
from estructo.modelo import Criterio
from test_cargas_area_entre_faces import _caso

GAMA = 25.0


def _pp_na_grelha(proj, ed, tipo):
    s = grelha.carregada(proj, ed, tipo.id, 1, 0)
    barras = {b.id: b for b in s.barras}
    tot = 0.0
    for c in s.cargas:
        b = barras[c.barra_id]
        if c.caso == "PP" and b.tipo == "grelha_laje":
            ni, nj = s.no(b.no_i), s.no(b.no_j)
            comp = abs(c.trecho[1] - c.trecho[0]) if c.trecho else math.dist((ni.x, ni.y), (nj.x, nj.y))
            tot += -c.q[2] * comp
    return tot


def test_peso_especifico_do_oraculo():
    proj, ed, _tipo, _laje = _caso()
    assert som.peso_especifico(proj, ed) == pytest.approx(GAMA, rel=1e-9)


def test_pp_da_macica_na_area_sem_descontar_pilares():
    proj, ed, tipo, _laje = _caso()
    assert _pp_na_grelha(proj, ed, tipo) == pytest.approx(GAMA * 0.12 * 18.24, rel=1e-9)


def test_criterio_nao_fica_com_a_area_de_carga():
    proj, ed, tipo, _laje = _caso()
    proj.criterios.append(Criterio("grelha_carga_laje_area_sem_pilares", False, "edifício", ed.id))
    assert _pp_na_grelha(proj, ed, tipo) == pytest.approx(GAMA * 0.12 * 18.20, rel=1e-9)
