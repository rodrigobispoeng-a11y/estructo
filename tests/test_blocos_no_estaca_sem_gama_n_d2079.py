"""D-2079 (OBRA-7, 13/12/2026): tensão do nó da estaca sem o γn, como o TQS (TensEst do BLOCO.LST).

Oráculo (cálculo à mão com a listagem do TQS da OBRA-7, BE19: FEq = 188,2 tf, 2 estacas ø40, θ = 65,2°):
σ = FEq · γf / (n · Ae · sen² θ) = 188,2 × 1,4 / (2 × 1 256,6 × 0,8241) = 0,1272 tf/cm² = 127,2 kgf/cm², o TensEst
de 126,2 da listagem (0,8 %); com γn = 1,2 seria 152,6. O γn (D-704) segue no tirante e no nó do pilar.
No Estructo as forças da treliça já trazem o γn: a tensão do nó da estaca sai dividida por ele (critério
`blocos_gama_n_no_estaca`, padrão 0 = sem γn). Conferido aqui: a razão entre as duas opções é exatamente γn nos nós
das estacas e 1 nos do pilar, e com γn = 1 as duas coincidem.
"""
from __future__ import annotations

import pytest

from estructo.fundacoes.blocos import calculo as ck
from estructo.fundacoes.blocos.cargas import ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros
from estructo.modelo import Criterio


def _nos(sobrescritas):
    b = Bloco("BE", retangulo(1.70, 0.70), 0.80, (Estaca("E1", -0.5, 0.0, 0.40), Estaca("E2", 0.5, 0.0, 0.40)),
              (PilarNoBloco("P", 0.0, 0.0, retangulo(0.80, 0.25)),), embutimento=0.10, fck=40.0, cobrimento=0.04)
    car = Carregamento("c", {"P": Esforcos(N=2200.0, My=170.0)}, fator_peso_proprio=1.4)
    r = ck.calcular_bloco(b, [Combinacao("c", ELU, (), car, False)], parametros(sobrescritas))
    return {n.id: n.sigma for n in r.combinacoes[0].nos.nos if n.sigma}


def test_tensao_da_biela_do_exemplo_do_tqs_a_mao():
    import math
    ae = math.pi * 40.0 ** 2 / 4
    sigma = 188.2 * 1.4 / (2 * ae * math.sin(math.radians(65.2)) ** 2) * 1000      # kgf/cm²
    assert sigma == pytest.approx(126.2, rel=0.01)
    assert sigma * 1.2 == pytest.approx(152.6, rel=0.01)


def test_no_da_estaca_sem_gama_n_e_pilar_igual():
    sem = _nos(())
    com = _nos([Criterio("blocos_gama_n_no_estaca", 1.0)])
    for k in ("E1", "E2"):
        assert com[k] / sem[k] == pytest.approx(1.2, rel=1e-12)
    for k in sem:
        if k.startswith("P"):
            assert com[k] == pytest.approx(sem[k], rel=1e-12)


def test_com_gama_n_1_as_duas_opcoes_coincidem():
    g1 = [Criterio("blocos_gama_n", 1.0)]
    assert _nos(g1) == pytest.approx(_nos(g1 + [Criterio("blocos_gama_n_no_estaca", 1.0)]), rel=1e-12)
