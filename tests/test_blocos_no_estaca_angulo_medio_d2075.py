"""D-2075 (Eng. Rodrigo, 12/12/2026): tensão das bielas junto à estaca com o ângulo médio pesado pela força,
σ = ΣV/(Ae·sen²θ), sen θ = ΣV/ΣF → σ = ΣF²/(ΣV·Ae); limite pela classe do nó (CTT/CCT/CCC, D-240).

À mão: bloco de 2 estacas ø40 em x = ±0,6, pilar 40 × 40 no centro, N = 1000 kN, My = 150 kN·m.
ΣV na estaca E1 = reação = N/2 − My/1,2 = 500 − 125 = 375 kN (equilíbrio vertical do nó; Ae = π·0,2² = 0,125664).
As bielas que chegam à E1 têm ângulos diferentes (P1.1/P1.3 mais deitadas, P1.2/P1.4 mais íngremes); ΣF é a soma
das forças delas no modelo. Antes (área repartida pela componente vertical), σ era ΣV/(Ae·sen²θ) da biela mais
deitada, maior que a média."""
import math

import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import nos as vn
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros


def test_estaca_com_bielas_em_angulos_diferentes():
    est = (Estaca("E1", -0.6, 0.0, 0.4), Estaca("E2", 0.6, 0.0, 0.4))
    b = Bloco("B", ((-1, -0.4), (1, -0.4), (1, 0.4), (-1, 0.4)), 0.8, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.4, 0.4)),), fck=30)
    car = Carregamento("ELU", {"P1": Esforcos(N=1000.0, My=150.0)}, com_peso_proprio=False)
    res = bt.resolver(bt.montar(b, car, bt.rigido_6gl(b, car), **parametros().trelica(b)), b)
    m = res.modelo
    k = next(i for i, n in enumerate(m.nos) if n.id == "E1")
    bielas = [r for r in res.barras if r.barra.tipo == "biela" and r.forca < 0 and k in (r.barra.i, r.barra.j)]
    tops = {round(m.nos[r.barra.i if r.barra.j == k else r.barra.j].xyz[0], 3) for r in bielas}
    assert len(tops) >= 2                                          # ângulos diferentes na mesma estaca
    soma_f = sum(-r.forca for r in bielas)
    ae = math.pi * 0.2 ** 2
    esperado = soma_f ** 2 / (375.0 * ae)
    assert vn.tensoes_estacas_angulo_medio(res)[k] == pytest.approx(esperado, rel=1e-4)
    v = vn.verificar(res, b).no("E1")
    assert v.sigma == pytest.approx(esperado, rel=1e-4)
    assert v.sigma < max(r.sigma_base for r in bielas if r.sigma_base is not None)
