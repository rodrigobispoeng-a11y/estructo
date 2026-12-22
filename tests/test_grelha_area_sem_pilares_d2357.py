"""VI.11z28 (D-2357, 19/12/2026): a carga distribuída da laje vai à grelha espalhada na área entre as faces das vigas,
sem descontar os pilares, como o TQS V26 («Área onde foi distribuída carga» do <planta>.LST; FOR*M.GRE da obra-padrão,
Transição, L1: 23,04 m² e «−.036» na permanente de 0,2 tf/m², com 23,026 do AREA do LDF daria «−.035»; nas maciças
das quatro plantas, as cargas permanentes e variáveis do Estructo arredondadas a 3 casas passam a bater com o .GRE em
todas as barras). O somatório da planta (a carga lançada) segue com a área do LDF (D-378).

Oráculo à mão (o caso de tests/test_cargas_area_entre_faces.py): laje de 4,00 × 5,00 m nos eixos, vigas 20 × 50 nos
quatro lados, pilares 40 × 40 nos cantos, variável de 2,0 kN/m².
- Entre as faces das vigas: 3,80 × 4,80 = 18,24 m² → na grelha, Σ q·L das barras da laje = 2,0 · 18,24 = 36,48 kN.
- Menos os cantos dos pilares (4 × 0,10 × 0,10): 18,20 m² → somatório 36,40 kN; com o critério «não», a grelha também.
"""
import math

import pytest

from estructo.analitico import grelha
from estructo.cargas import somatorios as som
from estructo.modelo import Criterio
from test_cargas_area_entre_faces import _caso


def _na_grelha(proj, ed, tipo, caso="Variável"):
    s = grelha.carregada(proj, ed, tipo.id, 1, 0)
    barras = {b.id: b for b in s.barras}
    tot = 0.0
    for c in s.cargas:
        b = barras[c.barra_id]
        if c.caso == caso and b.tipo == "grelha_laje":
            ni, nj = s.no(b.no_i), s.no(b.no_j)
            tot += -c.q[2] * math.dist((ni.x, ni.y), (nj.x, nj.y))
    return tot


def test_grelha_espalha_na_area_sem_descontar_pilares():
    proj, ed, tipo, _laje = _caso()
    assert _na_grelha(proj, ed, tipo) == pytest.approx(2.0 * 18.24, rel=1e-9)
    assert som.somar(proj, ed, tipo.id).total("Variável") == pytest.approx(2.0 * 18.20, rel=1e-9)


def test_criterio_nao_fica_com_a_area_de_carga():
    proj, ed, tipo, _laje = _caso()
    proj.criterios.append(Criterio("grelha_carga_laje_area_sem_pilares", False, "edifício", ed.id))
    assert _na_grelha(proj, ed, tipo) == pytest.approx(2.0 * 18.20, rel=1e-9)


def test_sem_pilares_nada_muda():
    proj, ed, tipo, _laje = _caso(pilares=False)
    assert _na_grelha(proj, ed, tipo) == pytest.approx(2.0 * 18.24, rel=1e-9)
