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

pytestmark = pytest.mark.usefixtures("segunda_ordem_modulo_norma_antes_d2600")          # D-2600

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
    # D-590: morre = planta a que o último lance chega
    ed.pilares += [el.Pilar("P1", nasce_pavimento_id=f.id, morre_pavimento_id=c.id),      # vai até a Cobertura
                   el.Pilar("P2", nasce_pavimento_id=f.id, morre_pavimento_id=c.id),
                   el.Pilar("P3", nasce_pavimento_id=t.id, morre_pavimento_id=c.id)]      # nasce no Tipo: não conta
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


def test_pavimentos_e_conjunto_misto_de_servico_no_modelo_iv():
    """A combinação de serviço com os dois conjuntos do Modelo IV (ELU_vertical e ELU_horizontal) era recusada; desde a
    D-374 (29/11/2026, com o vento ligado no padrão, D-368) ela soma os dois, como a de ELU (D-191), com o aviso.
    Oráculo: a reação combinada é 1,0·R(Permanente) + 1,0·R(Desaprumo 0°), componente a componente."""
    s, _mapa = _caso(100.0)
    r = cm.resolver_casos(s)
    c = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), ("Desaprumo 0°", 1.4)))
    assert any("S6-GAMA-Z-PAVIMENTOS" in a for a in dp.gama_z(s, r, c, pavimentos=2).avisos)
    car = cm.combinar(r, cm.CombinacaoAnalise("CAR", cb.CARACTERISTICA, (("Permanente", 1.0), ("Desaprumo 0°", 1.0))))
    assert any(a.startswith("G06-MODELO-IV") for a in car.avisos)
    for no, v in car.reacoes.items():
        esperado = [a + b for a, b in zip(r["Permanente"].reacoes[no], r["Desaprumo 0°"].reacoes[no])]
        assert v == pytest.approx(esperado, abs=1e-9)


def test_balanco_isolado_e_criterio_das_prumadas():
    """Pilar isolado em balanço: θ1 = 1/200 qualquer que seja H (11.3.3.4.1). θa do projeto: sem a redução (padrão),
    θa = θ1; com a redução ligada e n = 1 (um pilar), também θ1."""
    from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    assert dp.theta1(16.0, balanco_isolado=True) == pytest.approx(1 / 200)
    ed = Edificio("E", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                                  Pavimento("Cobertura", 9.0, 3.0, "Cobertura")])
    f, t, c = ed.pavimentos
    ed.pilares += [el.Pilar(f"P{k}", nasce_pavimento_id=f.id, morre_pavimento_id=c.id) for k in range(4)]   # D-590
    t.vigas.append(el.Viga("V1", pontos=[(0.0, 0.0), (4.0, 0.0)]))
    proj = Projeto(edificios=[ed])
    th, texto = dp.theta_do_projeto(proj, ed)
    assert th == pytest.approx(1 / 300) and "sem a redução" in texto          # H = 9: θ1 = 1/300
    proj.criterios.append(Criterio("analise_desaprumo_reducao_prumadas", 1.0, "edifício", ed.id))
    th, texto = dp.theta_do_projeto(proj, ed)
    assert th == pytest.approx(1 / 300 * math.sqrt((1 + 1 / 4) / 2)) and "n = 4" in texto


def test_deslocamento_no_offset():
    """u da ponta pelo corpo rígido: u + θ × o. θ = (0; 0,01; 0), o = (0; 0; 0,5): θ × o = (0,005; 0; 0)."""
    assert dp._deslocamento((0.001, 0.0, 0.0, 0.0, 0.01, 0.0), (0.0, 0.0, 0.5)) == pytest.approx((0.006, 0.0, 0.0))
    assert dp._deslocamento((0.0, 0.0, 0.0, 0.0, 0.0, 0.02), (0.3, 0.0, 0.0)) == pytest.approx((0.0, 0.006, 0.0))


def test_gama_z_com_cargas_distribuidas():
    """Balanço de 3 m com carga vertical distribuída wv (Permanente) e horizontal distribuída qh em X (caso horizontal):
    - M1 = qh·L²/2 (resultante qh·L a L/2 da base);
    - u(z) = qh·z²·(6L² − 4Lz + z²)/(24EI) (Timoshenko e Gere, balanço com carga uniforme);
    - ΔM = ∫ wv·u dz = wv·qh/(24EI)·(2L⁵ − L⁵ + L⁵/5) = wv·qh·L⁵/(20EI).
    Combinação com fatores 1 (o γz não depende de majorar tudo igual)."""
    s = _pilar_isolado()
    b = s.barras[0]
    wv, qh, L = 30.0, 1.0, 3.0
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Permanente", "ELU_vertical", "teste"),
                                      ct.CasoAnalise("Desaprumo 0°", "ELU_horizontal", "teste")),
                            cargas=(ct.CargaBarra("W", "Permanente", b.id, (0.0, 0.0, -wv), ()),
                                    ct.CargaBarra("H", "Desaprumo 0°", b.id, (qh, 0.0, 0.0), ())),
                            cargas_concentradas=()))
    r = cm.resolver_casos(s)
    c = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.0), ("Desaprumo 0°", 1.0)))
    g = dp.gama_z(s, r, c)
    assert g.m1 == pytest.approx(qh * L ** 2 / 2, rel=1e-12)
    assert g.delta_m == pytest.approx(wv * qh * L ** 5 / (20 * EI), rel=1e-9)
    assert not any("S6-GAMA-Z-LINEAR" in a for a in g.avisos)


def test_combinacoes_aceitam_os_casos_de_desaprumo():
    s, mapa = _caso(100.0)
    combs, _avisos = cm.combinacoes([k.id for k in s.casos], *cm.coeficientes_do_projeto(_projeto(), _projeto().edificios[0]))
    nomes = {n for c in combs for n, _f in c.parcelas}
    assert set(mapa) <= nomes


def _projeto():
    from estructo.modelo import Edificio, Projeto
    return Projeto(edificios=[Edificio("E", "Residencial")])


def test_esforco_pilar_exige_o_gama_z():
    from estructo.pilares.contrato import EsforcoPilar
    with pytest.raises(ValueError):
        EsforcoPilar("P1", "L", "base", 0.0, "ELU1", segunda_ordem_global=True)


def test_combinacao_sem_segunda_ordem_valida_nao_sai_de_primeira_ordem():
    """Pedido da frente de pilares (13/11): combinação com γz > 1,3 (P = 700, γz ≈ 1,45) ou instável (P = 5000, ΔM ≥ M1)
    não pode sair como 1ª ordem sem aviso. `segunda_ordem_global` a marca (combinação None) e `esforcos_de_pilares`
    recusa com S6-SEGUNDA-ORDEM-RECUSADA, citando a combinação. Sem `segunda_ordem`, a 1ª ordem segue disponível."""
    c = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4), ("Desaprumo 0°", 1.4)))
    for P in (700.0, 5000.0):
        s, _mapa = _caso(P)
        r = cm.resolver_casos(s)
        _gamas, mapa = dp.segunda_ordem_global(s, r, [c])
        assert mapa["ELU1"][0] is None
        with pytest.raises(ValueError, match="S6-SEGUNDA-ORDEM-RECUSADA.*ELU1"):
            cm.esforcos_de_pilares(s, r, [c], mapa)
        assert cm.esforcos_de_pilares(s, r, [c])


def test_momento_de_tombamento_nulo_e_segunda_ordem_desprezavel():
    """Desaprumos opostos com o mesmo fator se anulam (resultante horizontal nula): não há momento de tombamento,
    a 2ª ordem global é desprezável e a combinação sai com γz = 1 (fator 1), sem cair na mistura 1ª/2ª ordem."""
    s, _mapa = _caso(100.0)
    r = cm.resolver_casos(s)
    c = cm.CombinacaoAnalise("ELU3", cb.ELU, (("Permanente", 1.4), ("Desaprumo 0°", 1.4), ("Desaprumo 180°", 1.4)))
    gamas, mapa = dp.segunda_ordem_global(s, r, [c])
    assert gamas[0].valor is None
    assert mapa["ELU3"] == (c, 1.0)
    base = next(e for e in cm.esforcos_de_pilares(s, r, [c], mapa) if e.estacao == "base")
    assert base.segunda_ordem_global and base.gama_z == 1.0
    assert base.My == pytest.approx(0.0, abs=1e-9)
