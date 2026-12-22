"""VI.11e (D-2238, 14/12/2026): a carga distribuída da viga só no trecho deformável, como o TQS.

O FOR*.GRE do TQS V26 só carrega (FUZLL) as barras de concreto da viga; o trecho rígido dentro do pilar fica sem a
carga (obra-padrão, Tipo: 0,5 tf/m × 57,1 m deformáveis = 28,55 tf da GREFOR.LST, de 59,5 m de eixo).

Oráculo à mão (o mesmo caso de `test_cargas_k4b2`): pilares de 40 × 40, a face a 0,20 m do eixo e o trecho rígido até
0,20 − 0,15 = 0,05 m; o trecho deformável da V1 vai de 0,05 a 3,95 m (3,90 m). Alvenaria de 5 kN/m:
- padrão (como o TQS): 5 kN/m no trecho deformável, 5 × 3,90 = 19,5 kN, resultante em x = 2,0 (simétrica);
- critério em «não» (anterior, D-59): 20 kN (5 × 4,0 m do eixo) em 3,90 m = 5,128 kN/m.
"""
from __future__ import annotations

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares


def _portico(criterio=None):
    proj, ed, tipo, _laje = _caso()
    _pilares(ed, b=0.40, h=0.40)
    tipo.vigas[0].cargas.append(el.CargaAplicada("Permanente", 5.0))
    if criterio is not None:
        proj.criterios.append(Criterio("cargas_viga_sem_carga_no_rigido", criterio, "edifício", ed.id))
    return cg.carregar_portico(proj, ed, portico.gerar(proj, ed))


def test_padrao_carga_so_no_trecho_deformavel_como_o_tqs():
    p = _portico()
    v1 = [c for c in p.cargas if c.caso == "Permanente"]
    assert len(v1) == 1 and v1[0].q[2] == pytest.approx(-5.0, rel=1e-12)
    assert cg.balanco(p)["Permanente"] == pytest.approx((19.5, 0.0, 39.0), rel=1e-12, abs=1e-12)


def test_criterio_desligado_volta_ao_total_da_viga_inteira():
    p = _portico(False)
    v1 = [c for c in p.cargas if c.caso == "Permanente"]
    assert len(v1) == 1 and v1[0].q[2] == pytest.approx(-20.0 / 3.9, rel=1e-12)
    assert cg.balanco(p)["Permanente"] == pytest.approx((20.0, 0.0, 40.0), rel=1e-12, abs=1e-12)


def test_peso_proprio_da_viga_nao_muda():
    """O PP da viga é o volume sem os encontros (somatório), igual com o critério ligado ou desligado."""
    assert cg.balanco(_portico())["PP"] == pytest.approx(cg.balanco(_portico(False))["PP"], rel=1e-12)
