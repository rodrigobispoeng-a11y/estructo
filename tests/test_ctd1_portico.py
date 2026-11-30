"""Resultados do CT-D1-0 (TQS V26.8.42, 13/11/2026; números do TQS só na pasta privada) no pórtico.

D-261: o PORFOR.LST do TQS diz "Módulo de elasticidade considerado: Secante+10%", e o E do pórtico é 1,1 × o da grelha
(o da grelha é o Ecs da NBR 6118:2023 8.2.8). Aqui o critério portico_fator_modulo (padrão 1,1) multiplica E e G.
"""
import pytest

from estructo.analitico import grelha, portico
from estructo.modelo import Criterio
from test_solver_snapshot import E_C30, _com_carga_lateral, _pilar_isolado
from estructo.analitico.solver import snapshot as ss
from test_grelha_pavimento import _caso


def test_portico_usa_secante_mais_10_e_grelha_o_secante():
    s = _pilar_isolado()
    assert [m.fator_e for m in s.materiais] == [1.1]
    proj, ed, cob, _laje = _caso()
    assert [m.fator_e for m in grelha.gerar(proj, ed, cob.id).materiais] == [1.0]


def test_balanco_com_fator_do_criterio():
    """Pilar 20 × 60 em balanço de 3 m, q = 2 kN/m em X: δ = q·L⁴/(8·f·Ecs·I), I = 0,60·0,20³/12; f = 1,1 e 1,0."""
    s = _com_carga_lateral(_pilar_isolado(), (2.0, 0.0, 0.0))
    topo = next(n.id for n in s.nos if abs(n.z - 3.0) < 1e-9)
    i = 0.60 * 0.20 ** 3 / 12
    r = ss.resolver_snapshot(s, "Lateral")
    assert r.deslocamentos[topo][0] == pytest.approx(2.0 * 3.0 ** 4 / (8 * 1.1 * E_C30 * i), rel=1e-9)
    from dataclasses import replace
    s1 = replace(s, materiais=tuple(replace(m, fator_e=1.0) for m in s.materiais))
    r1 = ss.resolver_snapshot(s1, "Lateral")
    assert r1.deslocamentos[topo][0] == pytest.approx(2.0 * 3.0 ** 4 / (8 * E_C30 * i), rel=1e-9)


def test_criterio_muda_o_fator():
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    ed = Edificio("P", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    p = el.Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=ed.pavimentos[0].id,
                 morre_pavimento_id=ed.pavimentos[0].id)
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    ed.pilares.append(p)
    proj.criterios.append(Criterio("portico_fator_modulo", 1.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert [m.fator_e for m in s.materiais] == [1.0]
    assert any(p.chave == "portico_fator_modulo" and p.valor == 1.0 for p in s.parametros)
