"""S.3c-3: molas G7 na planta em que o pilar nasce (fundação), pela regra medida no .GRE da Fundação do Mod-Padrão
(D-183, hipótese medida, 12 pilares 35 × 14 e 40 × 19, pasta privada): o TQS usa um lance fictício de 1,0 m abaixo e
não soma o lance de cima (Σ = 1/1,0; Z = E·A/1,0).

Conta à mão (C30 granito, Ecs = (0,8 + 0,2·30/80)·5600·√30 MPa, NBR 6118:2023 8.2.8): P1 20 (X) × 40 (Y) nascendo na
Fundação (cota 0) e subindo até a Cobertura (3,0); V1 em X na Fundação, bw = 0,20, d = 0,20 (dimensão do pilar em X):
- giro em torno da viga (X): 4·E·(0,20·0,40³/12)·(1/1,0)/4; flexão (em torno de Y): 4·E·(1,0·0,20)·0,20³/12·(1/1,0)/4;
- Z: E·0,20·0,40/1,0.
"""
import math

import pytest

from estructo.analitico import grelha
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_grelha_pavimento import _pilar

ECS = (0.8 + 0.2 * 30 / 80) * 5600 * math.sqrt(30) * 1000      # kN/m²


def test_g7_na_fundacao_com_lance_ficticio_de_1_m():
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, _cob = ed.pavimentos
    p1 = _pilar(ed, "P1", 0.0, 0.0, fund, fund, b=0.20, h=0.40)
    _pilar(ed, "P2", 4.0, 0.0, fund, fund)
    fund.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    s = grelha.gerar(proj, ed, fund.id)
    assert s.erros == []
    assert any(d.codigo == "K3-G7-FUNDACAO" for d in s.diagnosticos)
    assert not any(d.codigo == "K3-G7-SEM-LANCE" for d in s.diagnosticos)
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == p1.id]
    e = ss.modulos(next(m.fck for m in s.materiais if m.id == v.mola_regra.material_id))[0]
    k = {(a, b): e * c for a, b, c in v.mola_regra.coeficientes}
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * (0.20 * 0.40 ** 3 / 12) / 1.0 / 4, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * (1.0 * 0.20) * 0.20 ** 3 / 12 / 1.0 / 4, rel=1e-9)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * 0.20 * 0.40 / 1.0, rel=1e-9)
