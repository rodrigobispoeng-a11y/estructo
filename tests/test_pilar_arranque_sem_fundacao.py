"""D-581 (pedido do Eng. Rodrigo de 26/11/2026 23h07 Cuiabá): arranque também no pilar sem fundação lançada, com o
comprimento de ancoragem pela bitola ou um valor fixo dos critérios. Arranque reto, sem gancho e sem estribos abaixo
do nível; a ancoragem no elemento de apoio fica como pendência.

Oráculo à mão, ℓb,nec reta (9.4.2.4 e 9.4.2.5, As,calc/As,ef = 1, α = 1, boa aderência, CA-50):
- φ12,5 em C30: fctk,inf = 0,21·30^(2/3) = 2,0275 MPa; fctd = 2,0275/1,4 = 1,4482; fbd = 2,25·1·1·1,4482 = 3,2585;
  fyd = 500/1,15 = 434,78; ℓb = (12,5/4)·434,78/3,2585 = 416,97 mm; mínimos 0,3ℓb = 125, 10φ = 125, 100 mm não
  governam: 41,7 cm → 45 cm (de 5 em 5 cm para cima);
- φ10 em C25: fctd = 0,21·25^(2/3)/1,4 = 1,2825; fbd = 2,8856; ℓb = 2,5·434,78/2,8856 = 376,7 mm → 40 cm.
Modelo de dois lances do U.13b (30 × 14, 4 φ10, C25, 3,00 m cada; `tests.test_pilar_armacao_modelo._modelo`):
arranque separado (pé-direito 3,00 > 2,00 m, D-421) com o traspasse de 40 cm no pé do Térreo; C = embutimento + 40.
"""
from __future__ import annotations

import pytest

from estructo.aplicacoes import pilares_do_modelo as pm


def test_comprimento_pela_bitola_e_valor_fixo():
    assert pm.arranque_sem_fundacao_m(30.0, 12.5) == pytest.approx(0.45)
    assert pm.arranque_sem_fundacao_m(25.0, 10.0) == pytest.approx(0.40)
    fixo = {"sem_fundacao": pm.ARRANQUE_VALOR_FIXO, "sem_fundacao_m": 0.75}
    assert pm.arranque_sem_fundacao_m(25.0, 10.0, fixo) == pytest.approx(0.75)


def _arranque(arm):
    return [(x.comprimento_cm, x.quantidade) for x in arm.posicoes if x.tipo == "arranque"]


def test_pilar_sem_fundacao_ganha_arranque_reto():
    from tests.test_pilar_armacao_modelo import _modelo, _resultado
    ed, p, fund, ter, es = _modelo()
    res = {(p.id, fund.id): _resultado([(600.0, 0.0, 0.0)]), (p.id, ter.id): _resultado([(600.0, 0.0, 0.0)])}
    *_, arm = pm.armar_dimensionado(ed, p, res, es)
    assert (arm.embutimento_arranque, arm.gancho_arranque_cm, arm.estribos_fundacao) == (pytest.approx(0.40), 0, 0)
    assert _arranque(arm) == [(40 + 40, 4)]
    assert any("arranque reto de 40 cm (D-581)" in t for t in arm.pendencias)
    fixo = {"sem_fundacao": pm.ARRANQUE_VALOR_FIXO, "sem_fundacao_m": 0.75}
    *_, arm = pm.armar_dimensionado(ed, p, res, es, arranque=fixo)
    assert _arranque(arm) == [(75 + 40, 4)]
    *_, arm = pm.armar(ed, p, arranque=fixo)                      # a partida, sem esforços, segue a mesma regra
    assert arm.embutimento_arranque == pytest.approx(0.75) and arm.gancho_arranque_cm == 0


def test_criterios_chegam_pelas_opcoes():
    from estructo.modelo import Obra, Projeto
    from tests.test_pilar_armacao_modelo import _modelo
    ed, *_ = _modelo()
    op = pm.opcoes_de_arranque(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]), ed)
    assert (op["sem_fundacao"], op["sem_fundacao_m"]) == ("Pela bitola (ℓb,nec)", pytest.approx(0.60))
