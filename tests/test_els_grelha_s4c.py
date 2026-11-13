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

from dataclasses import replace

from estructo.analitico import combinacoes as cm
from estructo.analitico.solver import snapshot as ss
from estructo.analitico import contrato as ct
from estructo.vigas import flexao as fx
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
    # fissurada com a taxa mínima do critério (0,15 % de 20 × 50 = 1,5 cm² embaixo, c = 4 cm, sem As′): conta à mão
    s = _grelha_v1(q=50.0)
    r = eg.resolver(s, c, proj, ed)
    delta, _mr, _ei = _oraculo(50.0, 1.5e-4)                 # só a face tracionada, sem As′ (D-189)
    meio = next(n.id for n in r.snapshot.nos if abs(n.x - 2.0) < 1e-9 and abs(n.y) < 1e-9)
    assert -r.resultado.deslocamentos[meio][2] == pytest.approx(delta, rel=1e-6)
    # o critério muda a taxa
    proj.criterios.append(Criterio("grelha_nl_taxa_minima", 0.003, "edifício", ed.id))
    r2 = eg.resolver(s, c, proj, ed)
    assert -r2.resultado.deslocamentos[meio][2] < -r.resultado.deslocamentos[meio][2]


B, H, L4 = 0.20, 0.50, 4.0
IC = B * H ** 3 / 12
MR = 1.5 * 0.3 * 30 ** (2 / 3) * 1000 * IC / (H / 2)          # kN·m (17.3.1, 8.2.5)
AE = 210000e3 / E_C30


def _i2(as_t, as_c, d=0.46, dc=0.04):
    a1, a0 = AE * (as_t + as_c), -AE * (as_t * d + as_c * dc)
    x = (-a1 + math.sqrt(a1 * a1 - 2 * B * a0)) / B
    return B * x ** 3 / 3 + AE * as_t * (d - x) ** 2 + AE * as_c * (x - dc) ** 2


def _ei(ma, i2):
    if ma <= MR:
        return E_C30 * IC
    r3 = (MR / ma) ** 3
    return E_C30 * (r3 * IC + (1 - r3) * i2)


def _apoios(s, x0_restr, x4_restr):
    """Restrições dos apoios em x = 0 e x = 4 (None tira o apoio)."""
    vs = []
    for v in s.vinculos:
        r = x0_restr if abs(s.no(v.no).x) < 1e-9 else x4_restr
        if r is not None:
            vs.append(replace(v, restricoes=r))
    return ct.com_hash(replace(s, vinculos=tuple(vs)))


ENGASTE = (False, False, True, True, True, False)
GARFO = (False, False, True, True, False, False)
QP = cm.CombinacaoAnalise("QP1", cb.QUASE_PERMANENTE, (("Permanente", 1.0),))


def test_balanco_com_momento_negativo():
    """Balanço de 4 m engastado em x = 0, q = 50 kN/m, As = 6 cm² só em cima (d = 0,46). M(x) = −q·(L − x)²/2 (traciona
    em cima); Ma da barra k = q·(L − k)²/2 (ponta do engaste). Flecha da ponta por trabalhos virtuais, m = L − x."""
    proj, ed = _proj()
    s = _apoios(_grelha_v1(q=50.0), ENGASTE, None)
    vigas = [b for b in s.barras if b.tipo == "grelha_viga"]
    r = eg.resolver(s, QP, proj, ed, {b.id: eg.ArmaduraBarra(0.0, 6e-4, 0.04, 0.04) for b in vigas})
    i2 = _i2(6e-4, 0.0)
    q = 50.0
    integrando = (Pol([L4, -1.0]) ** 3 * (q / 2)).integ()
    delta = sum((integrando(k + 1) - integrando(k)) / _ei(q * (L4 - k) ** 2 / 2, i2) for k in range(4))
    ponta = next(n.id for n in r.snapshot.nos if abs(n.x - 4.0) < 1e-9 and abs(n.y) < 1e-9)
    assert -r.resultado.deslocamentos[ponta][2] == pytest.approx(delta, rel=1e-6)


def test_viga_engastada_e_apoiada_itera_a_redistribuicao():
    """Hiperestática: engaste em x = 0 e apoio em x = 4, q = 50, As = As′ = 6 cm² a 4 cm (estádio II igual nos dois
    sinais). Oráculo iterado no teste pelo método das forças com o EI de cada barra (Ma = maior |M| nas pontas e no
    meio): R = ∫ q·(L − x)³/2/EI dx / ∫ (L − x)²/EI dx; M(x) = R·(L − x) − q·(L − x)²/2. Flecha em x = 2 pela redução
    (estrutura isostática base, balanço engastado em 0, carga unitária para baixo em x = 2: m = −(2 − x), com M > 0
    tracionando embaixo): δ = −∫₀² M·(2 − x)/EI dx (para baixo)."""
    proj, ed = _proj()
    s = _apoios(_grelha_v1(q=50.0), ENGASTE, GARFO)
    vigas = [b for b in s.barras if b.tipo == "grelha_viga"]
    r = eg.resolver(s, QP, proj, ed, {b.id: eg.ArmaduraBarra(6e-4, 6e-4, 0.04, 0.04) for b in vigas})
    i2, q = _i2(6e-4, 6e-4), 50.0
    u = Pol([L4, -1.0])
    ei = [E_C30 * IC] * 4
    for _ in range(200):
        num = sum(((u ** 3 * (q / 2)).integ()(k + 1) - (u ** 3 * (q / 2)).integ()(k)) / ei[k] for k in range(4))
        den = sum(((u ** 2).integ()(k + 1) - (u ** 2).integ()(k)) / ei[k] for k in range(4))
        R = num / den
        M = u * R - u ** 2 * (q / 2)
        novo = [_ei(max(abs(M(k)), abs(M(k + 0.5)), abs(M(k + 1))), i2) for k in range(4)]
        if max(abs(a - b) / b for a, b in zip(novo, ei)) < 1e-12:
            break
        ei = novo
    apoio = next(v.no for v in r.snapshot.vinculos if abs(r.snapshot.no(v.no).x - 4.0) < 1e-9)
    assert r.resultado.reacoes[apoio][2] == pytest.approx(R, rel=1e-4) and r.iteracoes > 3
    for b in vigas:
        k = int(round(min(r.snapshot.no(b.no_i).x, r.snapshot.no(b.no_j).x)))
        assert r.fatores[b.id] == pytest.approx(ei[k] / (E_C30 * IC), rel=1e-3)
    p = (M * Pol([2.0, -1.0])).integ()
    delta = -sum((p(min(k + 1, 2)) - p(k)) / ei[k] for k in range(2))
    meio = next(n.id for n in r.snapshot.nos if abs(n.x - 2.0) < 1e-9 and abs(n.y) < 1e-9)
    assert -r.resultado.deslocamentos[meio][2] == pytest.approx(delta, rel=1e-3)


def test_secoes_t_e_nervura_e_escala_por_intereixo():
    """T: bw 20, h 50, abas 30 (hf 10) e 50 (hf 12) → bf = 100, hf médio = (30·10 + 50·12)/80 = 11,25 cm.
    Nervura: bw 9 e 13 → 11, h 30, intereixo 61, capa 5; largura tributária 1,22 → escala 2."""
    t = ct.SecaoAnalitica("T", "T", 0, 0, 0, 0, 0, 0, True, (("bw", 0.2), ("h", 0.5), ("b_esq", 0.3), ("hf_esq", 0.1),
                                                              ("b_dir", 0.5), ("hf_dir", 0.12)))
    sec, e = eg._secao_fx(t)
    assert (sec.bw, sec.h, sec.bf, sec.hf, e) == pytest.approx((20.0, 50.0, 100.0, 11.25, 1.0))
    # Ic da T à mão (cm): áreas 20·50 e 80·11,25; y_cg do topo; Steiner
    a1, a2 = 20 * 50, 80 * 11.25
    yc = (a1 * 25 + a2 * 11.25 / 2) / (a1 + a2)
    ic = 20 * 50 ** 3 / 12 + a1 * (25 - yc) ** 2 + 80 * 11.25 ** 3 / 12 + a2 * (11.25 / 2 - yc) ** 2
    assert sec.inercia == pytest.approx(ic, rel=1e-12)
    n = ct.SecaoAnalitica("N", "T_nervura", 0, 0, 0, 0, 0, 0, True, (
        ("largura", 1.22), ("bw_inferior", 0.09), ("bw_superior", 0.13), ("h", 0.30), ("capa", 0.05),
        ("intereixo", 0.61)))
    sn, en = eg._secao_fx(n)
    assert (sn.bw, sn.h, sn.bf, sn.hf, en) == pytest.approx((11.0, 30.0, 61.0, 5.0, 2.0))
    # a barra de largura 2 intereixos com o dobro do momento e da armadura tem o mesmo fator que um intereixo
    arm1 = eg.ArmaduraBarra(1.0e-4, 0.0, 0.03, 0.03)
    arm2 = eg.ArmaduraBarra(2.0e-4, 0.0, 0.03, 0.03)
    args = dict(z_para_cima=True, fck=30.0, norma=ed_norma(), ecs_kn_m2=E_C30, taxa=0.0015, dist=0.04)
    f1, _ = eg.fator_branson(sn, 1.0, -20.0, armadura=arm1, **args)
    f2, _ = eg.fator_branson(sn, 2.0, -40.0, armadura=arm2, **args)
    assert f1 < 1.0 and f2 == pytest.approx(f1, rel=1e-12)


def ed_norma():
    return Edificio("E").norma


def test_combinacao_de_elu_recusada_e_aviso_sem_armadura_tracionada():
    proj, ed = _proj()
    s = _grelha_v1(q=50.0)
    with pytest.raises(ValueError, match="serviço"):
        eg.resolver(s, cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4),)), proj, ed)
    vigas = [b for b in s.barras if b.tipo == "grelha_viga"]
    r = eg.resolver(s, QP, proj, ed, {b.id: eg.ArmaduraBarra(1e-6, 6e-4, 0.04, 0.04) for b in vigas})
    assert not any("SEM-ARMADURA-TRACIONADA" in a for a in r.avisos)
    r = eg.resolver(s, QP, proj, ed, {b.id: eg.ArmaduraBarra(0.0, 6e-4, 0.04, 0.04) for b in vigas})
    assert any("SEM-ARMADURA-TRACIONADA" in a for a in r.avisos)
