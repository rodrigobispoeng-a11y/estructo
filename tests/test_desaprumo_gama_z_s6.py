"""S.6: desaprumo como ação horizontal e γz por combinação (D-191). Oráculos à mão.

θ1 = 1/(100·√H) entre 1/300 e 1/200 e θa = θ1·√((1 + 1/n)/2) (NBR 6118:2023, 11.3.3.4.1).

Pilar em balanço 20 × 60 de 3 m (fixture `_pilar_isolado`), carga P vertical no topo (caso Permanente, conjunto
ELU_vertical). Desaprumo: força θa·P no topo, na direção do caso. Flexão em X pela dimensão de 0,20:
I = 0,60·0,20³/12 = 4,0e-4 m⁴, E do pórtico = 1,1·Ecs (D-261), redutor dos pilares 0,8 (15.7.3, conjunto
ELU_horizontal). Deslocamento do topo do balanço com força F na ponta: u = F·L³/(3·E·I) (Timoshenko e Gere).
Combinação 1,4·Permanente + 1,4·Desaprumo 0°:
- M1 = 1,4·θa·P·L (força no topo, braço L acima da base);
- ΔM = 1,4·P·u, u = 1,4·θa·P·L³/(3·E·I) (o caso vertical centrado não desloca o topo na horizontal);
- γz = 1/(1 − ΔM/M1).
"""
import math
from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.fundacoes.blocos import cargas as cb
from test_solver_snapshot import E_POR, _pilar_isolado

I_X = 0.60 * 0.20 ** 3 / 12
EI = E_POR * 0.8 * I_X


def test_theta():
    assert dp.theta1(4.0) == pytest.approx(1 / 200)          # 1/(100·2) = 1/200, no limite
    assert dp.theta1(3.0) == pytest.approx(1 / 200)          # 1/173,2 > 1/200: limitado
    assert dp.theta1(9.0) == pytest.approx(1 / 300)          # 1/300, no limite
    assert dp.theta1(16.0) == pytest.approx(1 / 300)         # 1/400 < 1/300: limitado
    assert dp.theta1(6.25) == pytest.approx(1 / 250)         # 1/(100·2,5), entre os limites
    assert dp.theta_a(9.0, 4) == pytest.approx(1 / 300 * math.sqrt(1.25 / 2))
    assert dp.theta_a(9.0, 1) == pytest.approx(1 / 300)
    with pytest.raises(ValueError):
        dp.theta_a(9.0, 0)


def _caso(P):
    s = _pilar_isolado()
    b = s.barras[0]
    topo = 0.0 if s.no(b.no_i).z > s.no(b.no_j).z else 3.0
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Permanente", "ELU_vertical", "teste"),), cargas=(),
                            cargas_concentradas=(ct.CargaConcentrada("P", "Permanente", b.id, topo, (0.0, 0.0, -P),
                                                                     (0.0, 0.0, 0.0), ()),)))
    return dp.com_desaprumo(s, 0.005)


def test_casos_de_desaprumo():
    s, mapa = _caso(100.0)
    assert mapa == {"Desaprumo 0°": 0.0, "Desaprumo 90°": 90.0, "Desaprumo 180°": 180.0, "Desaprumo 270°": 270.0}
    assert {k.id: k.conjunto_id for k in s.casos}["Desaprumo 90°"] == "ELU_horizontal"
    f = {x.caso: x.forca for x in s.cargas_concentradas}
    assert f["Desaprumo 0°"] == pytest.approx((0.5, 0.0, 0.0))
    assert f["Desaprumo 270°"] == pytest.approx((0.0, -0.5, 0.0), abs=1e-15)
    assert dp.horizontais(s, mapa) == set(mapa)


def test_parametros_do_edificio():
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo import elementos as el
    ed = Edificio("E", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                                  Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    f, t, c = ed.pavimentos
    ed.pilares += [el.Pilar("P1", nasce_pavimento_id=f.id, morre_pavimento_id=t.id),      # vai até a Cobertura
                   el.Pilar("P2", nasce_pavimento_id=f.id, morre_pavimento_id=t.id),
                   el.Pilar("P3", nasce_pavimento_id=t.id, morre_pavimento_id=t.id)]      # nasce no Tipo: não conta
    assert dp.parametros_do_edificio(ed) == (6.0, 2)


@pytest.mark.parametrize("P", [100.0, 400.0])
def test_gama_z_do_balanco(P):
    s, _mapa = _caso(P)
    r = cm.resolver_casos(s)
    c = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), ("Desaprumo 0°", 1.4)))
    g = dp.gama_z(s, r, c)
    L, th = 3.0, 0.005
    m1 = 1.4 * th * P * L
    u = 1.4 * th * P * L ** 3 / (3 * EI)
    assert g.direcao == pytest.approx((1.0, 0.0))
    assert g.m1 == pytest.approx(m1, rel=1e-9)
    assert g.delta_m == pytest.approx(1.4 * P * u, rel=1e-9)
    assert g.valor == pytest.approx(1 / (1 - 1.4 * P * u / m1), rel=1e-9)
    assert any("G06-MODELO-IV" in a for a in g.avisos)


def test_esforcos_de_pilares_com_segunda_ordem_global():
    """P = 400: γz = 1/(1 − 1,4·400·u/M1) ≈ 1,216, entre 1,1 e 1,3: horizontais × 0,95·γz. Na base, |My| = 1,4·k·θa·P·L
    (só o desaprumo flete; P é centrado). Com P = 100, γz < 1,1 (nós fixos): fator 1, mas o campo diz que foi
    considerada."""
    for P, maior in ((400.0, True), (100.0, False)):
        s, _mapa = _caso(P)
        r = cm.resolver_casos(s)
        c = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), ("Desaprumo 0°", 1.4)))
        gamas, mapa = dp.segunda_ordem_global(s, r, [c])
        g = gamas[0].valor
        assert bool(g > 1.1) == maior and g < 1.3
        k = 0.95 * g if maior else 1.0
        base = next(e for e in cm.esforcos_de_pilares(s, r, [c], mapa) if e.estacao == "base")
        assert base.segunda_ordem_global and base.gama_z == pytest.approx(g)
        assert abs(base.My) == pytest.approx(1.4 * k * 0.005 * P * 3.0, rel=1e-9)
        assert base.N == pytest.approx(1.4 * P, rel=1e-9)
        primeira = next(e for e in cm.esforcos_de_pilares(s, r, [c]) if e.estacao == "base")
        assert not primeira.segunda_ordem_global and primeira.gama_z is None


def test_nao_aplicavel_e_acima_de_1_3():
    s, _mapa = _caso(100.0)
    r = cm.resolver_casos(s)
    so_vertical = cm.CombinacaoAnalise("ELU2", cb.ELU, (("Permanente", 1.4),))
    assert dp.gama_z(s, r, so_vertical).valor is None
    # P grande: ΔM/M1 = 1,4·P·u/M1 cresce com P; P = 700 dá γz ≈ 1,45 (> 1,3): aviso e sem majoração
    s, _mapa = _caso(700.0)
    r = cm.resolver_casos(s)
    c = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), ("Desaprumo 0°", 1.4)))
    g = dp.gama_z(s, r, c)
    assert g.valor > 1.3 and any("S6-GAMA-Z-ACIMA" in a for a in g.avisos)
    assert dp.majorada(s, c, g) is None
    # P enorme: ΔM ≥ M1, não aplicável
    s, _mapa = _caso(5000.0)
    r = cm.resolver_casos(s)
    g = dp.gama_z(s, r, c)
    assert g.valor is None and any("S6-GAMA-Z-INSTAVEL" in a for a in g.avisos)


def test_pavimentos_e_conjunto_misto_de_servico_recusado():
    s, _mapa = _caso(100.0)
    r = cm.resolver_casos(s)
    c = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), ("Desaprumo 0°", 1.4)))
    assert any("S6-GAMA-Z-PAVIMENTOS" in a for a in dp.gama_z(s, r, c, pavimentos=2).avisos)
    with pytest.raises(ValueError, match="conjuntos de rigidez"):
        cm.combinar(r, cm.CombinacaoAnalise("CAR", cb.CARACTERISTICA, (("Permanente", 1.0), ("Desaprumo 0°", 1.0))))
