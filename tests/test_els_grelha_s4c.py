"""S.4c: grelha com a rigidez fissurada (Branson por barra, 17.3.2.1.1).

Oráculo independente: a viga biapoiada da grelha (L = 4 m, barras de 1 m, 20 × 50, C30) é isostática, então o momento
não depende da rigidez: M(x) = q·x·(L − x)/2. Com q = 50 kN/m, o maior |M| de cada barra (pontas e meio) é 75 kN·m
(barras das pontas) e 100 kN·m (barras do meio). À mão:
- Ic = 0,20·0,50³/12; yt = 0,25; fct,m = 0,3·30^(2/3) MPa (8.2.5); Mr = 1,5·fct,m·Ic/yt (17.3.1);
- estádio II com As = 6 cm² a 4 cm da face de baixo (d = 0,46) e As′ a 4 cm do topo (αe·As′, como o Bastos):
  b·x²/2 + αe·As′·(x − d′) = αe·As·(d − x), III = b·x³/3 + αe·As·(d − x)² + αe·As′·(x − d′)²,
  αe = 210 000/Ecs (8.3.5; Ecs = 26 838,4 MPa do C30, 8.2.8);
- (EI)k = Ecs·[(Mr/Ma)³·Ic + (1 − (Mr/Ma)³)·III] por barra;
- flecha no meio por trabalhos virtuais (Timoshenko & Gere): δ = Σ ∫ M·m/(EI)k dx, m = x/2 até o meio.
"""
import math

import pytest
from numpy.polynomial import Polynomial as Pol

from estructo.analitico import combinacoes as cm
from estructo.analitico import els_grelha as eg
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import Criterio, Edificio, Obra, Projeto
from test_solver_snapshot import E_C30, _grelha_v1


def _proj():
    ed = Edificio("E")
    return Projeto(obra=Obra("X"), edificios=[ed]), ed


def _oraculo(q, as_inf, as_sup=0.0):
    b, h, d, L = 0.20, 0.50, 0.46, 4.0
    ic = b * h ** 3 / 12
    fct = 0.3 * 30 ** (2 / 3) * 1000                          # kN/m²
    mr = 1.5 * fct * ic / (h / 2)
    ae = 210000e3 / E_C30
    dc = 0.04
    # b·x²/2 + αe·As′·(x − d′) = αe·As·(d − x)  →  (b/2)·x² + αe·(As + As′)·x − αe·(As·d + As′·d′) = 0
    a1, a0 = ae * (as_inf + as_sup), -ae * (as_inf * d + as_sup * dc)
    x = (-a1 + math.sqrt(a1 * a1 - 2 * b * a0)) / b
    i2 = b * x ** 3 / 3 + ae * as_inf * (d - x) ** 2 + ae * as_sup * (x - dc) ** 2
    def ei(ma):
        if ma <= mr:
            return E_C30 * ic
        r3 = (mr / ma) ** 3
        return E_C30 * (r3 * ic + (1 - r3) * i2)
    M = Pol([0.0, q * L / 2, -q / 2])
    delta = 0.0
    for x0, ma in ((0.0, q * 1 * 3 / 2), (1.0, q * 2 * 2 / 2)):
        m = Pol([0.0, 0.5])
        p = (M * m).integ()
        delta += 2 * (p(x0 + 1) - p(x0)) / ei(ma)              # simetria: as duas metades
    return delta, mr, ei


def test_viga_fissurada_bate_com_branson_a_mao():
    proj, ed = _proj()
    s = _grelha_v1(q=50.0)
    c = cm.CombinacaoAnalise("QP1", cb.QUASE_PERMANENTE, (("Permanente", 1.0),))
    vigas = [b for b in s.barras if b.tipo == "grelha_viga"]
    arm = {b.id: eg.ArmaduraBarra(6e-4, 0.0, 0.04, 0.04) for b in vigas}
    r = eg.resolver(s, c, proj, ed, arm)
    delta, mr, ei = _oraculo(50.0, 6e-4)
    assert mr < 75.0
    meio = next(n.id for n in r.snapshot.nos if abs(n.x - 2.0) < 1e-9 and abs(n.y) < 1e-9)
    assert -r.resultado.deslocamentos[meio][2] == pytest.approx(delta, rel=1e-6)
    ic = E_C30 * 0.20 * 0.50 ** 3 / 12
    for b in vigas:
        x0 = min(r.snapshot.no(b.no_i).x, r.snapshot.no(b.no_j).x)
        ma = 75.0 if x0 in (0.0, 3.0) else 100.0
        assert r.fatores[b.id] == pytest.approx(ei(ma) / ic, rel=1e-6)
    assert r.avisos == () and r.iteracoes <= 3      # isostática: o momento não muda, converge logo


def test_sem_fissurar_fica_linear_e_sem_armadura_usa_a_minima():
    proj, ed = _proj()
    s = _grelha_v1(q=5.0)                            # M máx = 10 kN·m < Mr ≈ 36 kN·m
    c = cm.CombinacaoAnalise("QP1", cb.QUASE_PERMANENTE, (("Permanente", 1.0),))
    r = eg.resolver(s, c, proj, ed)
    assert set(r.fatores.values()) == {1.0}
    lin = cm.combinar(cm.resolver_casos(s), c)
    meio = next(n.id for n in s.nos if abs(n.x - 2.0) < 1e-9 and abs(n.y) < 1e-9)
    assert r.resultado.deslocamentos[meio][2] == pytest.approx(lin.deslocamentos[meio][2], rel=1e-9)
    assert any("S4C-ARMADURA-MINIMA" in a for a in r.avisos)
    # fissurada com a taxa mínima do critério (0,15 % de 20 × 50 = 1,5 cm² embaixo, c = 4 cm): mesma conta à mão
    s = _grelha_v1(q=50.0)
    r = eg.resolver(s, c, proj, ed)
    delta, _mr, _ei = _oraculo(50.0, 1.5e-4, 1.5e-4)
    meio = next(n.id for n in r.snapshot.nos if abs(n.x - 2.0) < 1e-9 and abs(n.y) < 1e-9)
    assert -r.resultado.deslocamentos[meio][2] == pytest.approx(delta, rel=1e-6)
    # o critério muda a taxa
    proj.criterios.append(Criterio("grelha_nl_taxa_minima", 0.003, "edifício", ed.id))
    r2 = eg.resolver(s, c, proj, ed)
    assert -r2.resultado.deslocamentos[meio][2] < -r.resultado.deslocamentos[meio][2]
