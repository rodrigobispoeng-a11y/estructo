"""U.11d (D-232, D-363): pilar com `pilar_parede = "Discretizado"` no pórtico, uma barra por lâmina
(`pilares.laminas`), ligada ao nó do centroide em cada nível por trecho rígido (offset), como o TQS discretiza a L, a U
e o pilar-parede (hipótese até o CT-D6).

Pilar em L, abas 1,20 × 0,20 (ao longo de u) e 1,00 × 0,20 (ao longo de v), Canto 1, de 0 a 3,0 m (H = 3,0), base no
solo. Cálculo à mão, eixos locais com a origem no canto 1 da caixa:
- L1: u 0..1,20, v 0..0,20, A1 = 0,24, centro (0,60; 0,10); L2: u 0..0,20, v 0,20..1,00, A2 = 0,16, centro (0,10; 0,60);
  A = 0,40; centroide (0,24·0,60 + 0,16·0,10)/0,40 = 0,40 e (0,24·0,10 + 0,16·0,60)/0,40 = 0,30;
  d1 = (0,20; −0,20), d2 = (−0,30; 0,30).
- Momentos de 2ª ordem da seção no centroide (Steiner): Suu = ∫u'² dA = 0,2·1,2³/12 + 0,24·0,04 + 0,8·0,2³/12 +
  0,16·0,09 = 0,0288 + 0,0096 + 0,000533 + 0,0144 = 0,053333; Svv = 1,2·0,2³/12 + 0,0096 + 0,2·0,8³/12 + 0,0144 =
  0,0008 + 0,0096 + 0,008533 + 0,0144 = 0,033333; Suv = 0,24·(0,2)(−0,2) + 0,16·(−0,3)(0,3) = −0,024.

1. Peso próprio (γ = 25 kN/m³): a carga de cada lâmina é proporcional à área, como a rigidez axial; as duas encurtam
   igual, sem esforço entre elas: N1 = 25·0,24·3,0 = 18,0 kN e N2 = 25·0,16·3,0 = 12,0 kN na base; resultante 30,0 kN
   no centroide, sem momento.
2. Momento M no topo (nó do centroide): as lâminas ligadas nas duas pontas por corpos rígidos, cada uma com V = 0 e
   Δ = θ·H/2 (balanço com momento na ponta), têm curvatura uniforme e a seção composta segue a hipótese de Navier:
   σ = b·u' + c·v' (compressão +), com Mv = b·Suu + c·Suv e −Mu = b·Suv + c·Svv (força σ·dA para baixo em (u, v) tem
   momento (−σ·v, +σ·u), `pilares.contrato`). Por lâmina: N_i = A_i·(b·d_iu + c·d_iv); momento próprio em torno do
   centro da lâmina Mv_i = b·Suu_i, Mu_i = −c·Svv_i (Suv_i = 0 no retângulo). Nos eixos da lâmina (1 do (u0, v0) ao
   (u1, v1), 2 = 1 girado de +90°): L1 tem 1 = +u, 2 = +v (M_plano = Mv_1, M_fora = Mu_1); L2 tem 1 = +v, 2 = −u
   (M_plano = M·e2 = −Mu_2, M_fora = M·e1 = Mv_2; conferência do sinal pelo contrato: com c > 0 a compressão cresce
   para +v e M_plano = c·Svv_2 > 0 comprime a ponta (u1, v1) de cima). Independe de E.
   Com My = 100 kN·m e ângulo 0: Mu = 0, Mv = 100 → c = 0,72·b, b·(0,053333 − 0,01728) = 100, b = 2773,67,
   c = 1997,04; N1 = 0,048·(b − c) = 37,28 kN (comprime), N2 = −37,28 kN.
3. Força P = 10 kN em +x no topo: a resultante na base, pelo equilíbrio do balanço, é Vx = 10 kN e My = 3,0·10 = 30 kN·m
   (r × F com r = (0; 0; 3)), sem torção (a força passa pelo nó do centroide).
"""
from __future__ import annotations

import dataclasses
import math

import pytest

from estructo.analitico import cargas, combinacoes as cbn, portico
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Pavimento
from estructo.modelo import elementos as el
from tests.test_portico_espacial import _pilar, _projeto

H = 3.0
A1, A2 = 0.24, 0.16
D1, D2 = (0.20, -0.20), (-0.30, 0.30)
SUU = 0.2 * 1.2 ** 3 / 12 + A1 * 0.04 + 0.8 * 0.2 ** 3 / 12 + A2 * 0.09
SVV = 1.2 * 0.2 ** 3 / 12 + A1 * 0.04 + 0.2 * 0.8 ** 3 / 12 + A2 * 0.09
SUV = A1 * 0.2 * -0.2 + A2 * -0.3 * 0.3
PROPRIOS = {"L1": (0.2 * 1.2 ** 3 / 12, 1.2 * 0.2 ** 3 / 12), "L2": (0.8 * 0.2 ** 3 / 12, 0.2 * 0.8 ** 3 / 12)}
TESTE = cbn.CombinacaoAnalise("T", "característica", (("Teste", 1.0),))


def _ed(parede="Discretizado", angulo=0.0):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, H, "Fundação"), Pavimento("Cobertura", H, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P1", 0.0, 0.0, 0.2, 0.2, fund, fund, forma="Em L", canto_abas="Canto 1")
    for lc in p.lances:
        el.definir_abas(p, lc, [(1.2, 0.2), (1.0, 0.2)])
    p.pilar_parede, p.angulo = parede, angulo
    return proj, ed, p


def _com_carga(snap, forca=(0.0, 0.0, 0.0), momento=(0.0, 0.0, 0.0)):
    topo = max((n for n in snap.nos if any(o.elemento_id for o in n.origem)), key=lambda n: n.z)
    carga = ct.CargaNodal("N-teste", "Teste", topo.id, forca, momento, ())
    return ct.com_hash(dataclasses.replace(snap, casos=snap.casos + (ct.CasoAnalise("Teste", "ELS"),),
                                           cargas_nodais=(carga,)))


def _navier(mu, mv):
    """(b, c) de σ = b·u' + c·v' para o momento local (Mu, Mv)."""
    det = SUU * SVV - SUV ** 2
    b = (mv * SVV + mu * SUV) / det
    c = (-mu * SUU - mv * SUV) / det
    return b, c


def test_uma_barra_por_lamina_com_offsets_ao_centroide():
    proj, ed, p = _ed()
    s = portico.gerar(proj, ed)
    assert s.erros == []
    lams = [b for b in s.barras if any(o.motivo.startswith("lamina:") for o in b.origem)]
    assert sorted(o.motivo for b in lams for o in b.origem if o.motivo.startswith("lamina:")) == ["lamina:L1",
                                                                                                    "lamina:L2"]
    assert all(b.origem[0].motivo == "lance_pilar" for b in lams)
    offs = {o.id: o.vetor for o in s.offsets}
    for b in lams:
        lam = next(o.motivo[7:] for o in b.origem if o.motivo.startswith("lamina:"))
        d = D1 if lam == "L1" else D2
        assert offs[b.offset_i] == pytest.approx((*d, 0.0), abs=1e-9)
        assert offs[b.offset_j] == pytest.approx((*d, 0.0), abs=1e-9)
        assert {x.id: x for x in s.secoes}[b.secao_id].area == pytest.approx(A1 if lam == "L1" else A2, rel=1e-12)
    # sem "Discretizado", a mesma L é uma barra poligonal só
    proj0, ed0, _p0 = _ed("Não")
    s0 = portico.gerar(proj0, ed0)
    assert not [b for b in s0.barras if any(o.motivo.startswith("lamina:") for o in b.origem)]


def test_peso_proprio_reparte_pela_area():
    proj, ed, p = _ed()
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert snap.erros == []
    rs = {"PP": ss.resolver_snapshot(snap, "PP")}
    pp = cbn.CombinacaoAnalise("PP", "característica", (("PP", 1.0),))
    lam = {(e.lamina, e.estacao): e for e in cbn.esforcos_de_laminas(snap, rs, [pp])}
    assert lam[("L1", "base")].N == pytest.approx(25.0 * A1 * H, rel=1e-6)
    assert lam[("L2", "base")].N == pytest.approx(25.0 * A2 * H, rel=1e-6)
    (base,) = [e for e in cbn.esforcos_de_pilares(snap, rs, [pp]) if e.estacao == "base"]
    assert base.N == pytest.approx(25.0 * 0.40 * H, rel=1e-6)
    assert (base.Mx, base.My, base.T) == pytest.approx((0.0, 0.0, 0.0), abs=1e-6)


@pytest.mark.parametrize("angulo", [0.0, math.radians(30.0)])
def test_momento_no_topo_segue_navier_por_lamina(angulo):
    proj, ed, p = _ed(angulo=angulo)
    snap = _com_carga(portico.gerar(proj, ed), momento=(0.0, 100.0, 0.0))
    rs = {"Teste": ss.resolver_snapshot(snap, "Teste")}
    c, s_ = math.cos(angulo), math.sin(angulo)
    mu, mv = s_ * 100.0, c * 100.0                       # Mu = c·Mx + s·My, Mv = −s·Mx + c·My
    b, cc = _navier(mu, mv)
    if angulo == 0.0:
        assert (b, cc) == pytest.approx((2773.67, 1997.04), rel=1e-5)
    lam = {(e.lamina, e.estacao): e for e in cbn.esforcos_de_laminas(snap, rs, [TESTE])}
    assert {k[1] for k in lam} == {"base", "topo"}
    for est in ("base", "topo"):
        for nome, a, d in (("L1", A1, D1), ("L2", A2, D2)):
            e = lam[(nome, est)]
            suu_i, svv_i = PROPRIOS[nome]
            mv_i, mu_i = b * suu_i, -cc * svv_i
            plano, fora = (mv_i, mu_i) if nome == "L1" else (-mu_i, mv_i)
            assert e.N == pytest.approx(a * (b * d[0] + cc * d[1]), rel=1e-4, abs=1e-6), (nome, est)
            assert e.M_plano == pytest.approx(plano, rel=1e-4, abs=1e-6), (nome, est)
            assert e.M_fora == pytest.approx(fora, rel=1e-4, abs=1e-6), (nome, est)
            assert (e.V_plano, e.V_fora, e.T) == pytest.approx((0.0, 0.0, 0.0), abs=1e-6), (nome, est)
    if angulo == 0.0:
        assert lam[("L1", "base")].N == pytest.approx(37.28, rel=1e-3)
    # a resultante no centroide é o momento aplicado
    for e in cbn.esforcos_de_pilares(snap, rs, [TESTE]):
        assert (e.N, e.Mx, e.My, e.T) == pytest.approx((0.0, 0.0, 100.0, 0.0), abs=1e-6)


def test_forca_no_topo_resultante_pelo_equilibrio():
    proj, ed, p = _ed()
    snap = _com_carga(portico.gerar(proj, ed), forca=(10.0, 0.0, 0.0))
    rs = {"Teste": ss.resolver_snapshot(snap, "Teste")}
    por = {e.estacao: e for e in cbn.esforcos_de_pilares(snap, rs, [TESTE])}
    assert (por["base"].Vx, por["base"].Vy) == pytest.approx((10.0, 0.0), abs=1e-6)
    assert (por["base"].Mx, por["base"].My, por["base"].T) == pytest.approx((0.0, 30.0, 0.0), abs=1e-6)
    assert (por["topo"].Mx, por["topo"].My) == pytest.approx((0.0, 0.0), abs=1e-6)
    # as lâminas somam a força
    lam = [e for e in cbn.esforcos_de_laminas(snap, rs, [TESTE]) if e.estacao == "base"]
    assert sum(e.N for e in lam) == pytest.approx(0.0, abs=1e-6)


def test_retangular_discretizado_e_uma_lamina_sem_offset():
    proj, ed = _projeto([Pavimento("Fundação", 0.0, H, "Fundação"), Pavimento("Cobertura", H, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P1", 0.0, 0.0, 0.20, 1.50, fund, fund)
    p.pilar_parede = "Discretizado"
    s = portico.gerar(proj, ed)
    (b,) = [b for b in s.barras if b.origem[0].motivo == "lance_pilar"]
    assert b.offset_i is None and b.offset_j is None
    assert {x.id: x for x in s.secoes}[b.secao_id].area == pytest.approx(0.30, rel=1e-12)
    snap = _com_carga(s, momento=(50.0, 0.0, 0.0))
    rs = {"Teste": ss.resolver_snapshot(snap, "Teste")}
    (e,) = [e for e in cbn.esforcos_de_laminas(snap, rs, [TESTE]) if e.estacao == "base"]
    # lâmina ao longo de v (h > b): 1 = +v, 2 = −u; Mx = 50 → M_fora = M·e1 = 0, M_plano = M·e2 = −50
    assert (e.lamina, e.M_plano, e.M_fora) == ("L1", pytest.approx(-50.0, abs=1e-6), pytest.approx(0.0, abs=1e-6))


def test_u_peso_proprio_por_lamina():
    """U de alma 1,60 × 0,20 e abas 0,80 × 0,20: lâminas L1 = 1,60·0,20 = 0,32, L2 = L3 = 0,20·0,60 = 0,12 m²; pelo
    mesmo argumento do item 1, N_i = 25·A_i·3,0 = 24,0; 9,0; 9,0 kN, resultante 42,0 kN sem momento."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, H, "Fundação"), Pavimento("Cobertura", H, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P1", 0.0, 0.0, 0.2, 0.2, fund, fund, forma="Em U")
    for lc in p.lances:
        el.definir_abas(p, lc, [(1.6, 0.2), (0.8, 0.2), (0.8, 0.2)])
    p.pilar_parede, p.angulo = "Discretizado", math.radians(-50.0)
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert snap.erros == []
    rs = {"PP": ss.resolver_snapshot(snap, "PP")}
    pp = cbn.CombinacaoAnalise("PP", "característica", (("PP", 1.0),))
    lam = {e.lamina: e.N for e in cbn.esforcos_de_laminas(snap, rs, [pp]) if e.estacao == "base"}
    assert lam == pytest.approx({"L1": 24.0, "L2": 9.0, "L3": 9.0}, rel=1e-6)
    (base,) = [e for e in cbn.esforcos_de_pilares(snap, rs, [pp]) if e.estacao == "base"]
    assert (base.N, base.Mx, base.My, base.T) == pytest.approx((42.0, 0.0, 0.0, 0.0), abs=1e-6)
