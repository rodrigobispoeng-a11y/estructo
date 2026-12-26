"""S.11e3e (D-1052, Eng. Rodrigo 30/11/2026): divisor da inércia à torção dos pilares no pórtico, como o TQS.

Oráculo à mão (torção uniforme de Saint-Venant, Timoshenko e Goodier, *Theory of Elasticity*, 3.ª ed., cap. 10): pilar
20 × 40 engastado na base, momento de torção T no topo, altura H = 3 m. Giro do topo θ = T·H/(G·J/n), com
- J do retângulo b × h (b ≤ h): J = β·b³·h, β = 1/3 − 0,21·(b/h)·(1 − (b/h)⁴/12) (Roark, 7.ª ed., tabela 10.7, caso 4),
  b/h = 0,5 → β = 1/3 − 0,105·(1 − 0,0625/12) = 0,228880; J = 0,228880 · 0,008 · 0,4 = 7,3242·10⁻⁴ m⁴;
- G = Ecs/2,4 (NBR 6118:2023, 8.2.9), Ecs do C30 pela 8.2.8 (granito): Eci = 5600·√30 = 30 672,46 MPa,
  αi = 0,8 + 0,2·30/80 = 0,875, Ecs = 26 838,4 MPa; vezes 1,1 do pórtico (D-261) = 29 522,3 MPa; G = 12 300,9 MPa.
A base tem a mola à torção do padrão (`portico_mola_base_torcao`, K = 500 000 kN·m/rad, padrão atual do critério), em série com o pilar:
θ = T·H·n/(G·J) + T/K. Tolerância 0,5 % (β da tabela contra o J do cálculo de seção do código), fixada antes de rodar.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

T, H, K_BASE = 5.0, 3.0, 500000.0
J_MAO = (1 / 3 - 0.21 * 0.5 * (1 - 0.5 ** 4 / 12)) * 0.2 ** 3 * 0.4
G_MAO = 5600 * 30 ** 0.5 * (0.8 + 0.2 * 30 / 80) * 1.1 / 2.4 * 1000.0      # kN/m²


def _giro(divisor):
    ed = Edificio("T", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, H, "Fundação"),
                                                  Pavimento("Piso", H, 3.0, "Tipo")])
    fund = ed.pavimentos[0]
    p = el.Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.40
    ed.pilares.append(p)
    proj = Projeto(edificios=[ed])
    if divisor is not None:
        proj.criterios.append(Criterio("portico_divisor_torcao_pilares", divisor, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    topo = max(s.nos, key=lambda n: n.z).id
    snap = replace(s, casos=(ct.CasoAnalise("T", "ELU_horizontal"),),
                   cargas_nodais=(ct.CargaNodal("MT", "T", topo, (0.0, 0.0, 0.0), (0.0, 0.0, T),
                                                (ct.OrigemAnalitica("T", 1, "carga", None, 0, 1, "teste"),)),))
    r = ss.resolver_snapshot(ct.com_hash(snap), "T")
    return r.deslocamentos[topo][5], s


def test_giro_do_topo_pela_torcao_de_saint_venant_com_o_divisor():
    theta1, s = _giro(1.0)
    theta100, _ = _giro(100.0)
    assert theta1 == pytest.approx(T * H / (G_MAO * J_MAO) + T / K_BASE, rel=5e-3)
    assert theta100 == pytest.approx(T * H / (G_MAO * J_MAO / 100.0) + T / K_BASE, rel=5e-3)
    # a parte do pilar escala exatamente com n (rigidez linear em J)
    assert (theta100 - T / K_BASE) / (theta1 - T / K_BASE) == pytest.approx(100.0, rel=1e-6)


def test_padrao_e_o_do_tqs_e_vale_em_todos_os_conjuntos():
    theta, s = _giro(None)
    assert theta == pytest.approx(T * H / (G_MAO * J_MAO / 100.0) + T / K_BASE, rel=5e-3)
    barra = next(b for b in s.barras if b.origem[0].motivo == "lance_pilar")
    assert {c: m[3] for c, m in barra.modificadores} == {"ELS": 0.01, "ELU_horizontal": 0.01, "ELU_vertical": 0.01}
