"""V.4b: flecha das vigas pela grelha do pavimento (D-287, D-290).

Oráculos independentes:
- deformada da viga biapoiada fissurada da grelha não linear (S.4c) pelo trabalho virtual com a rigidez de Branson por
  barra, à mão no teste do S.4c (`_oraculo`: δ = Σ ∫ M·m/(EI)k dx, Timoshenko & Gere), e a forma da elástica linear
  sem fissurar: w(x) = q·x·(L³ − 2L·x² + x³)/(24·EI);
- flecha do vão sobre uma deformada montada à mão (recalque de apoio linear + parábola), com a corda dos apoios, a
  fluência αf = Δξ/(1 + 50ρ′), ξ(t0) = 0,68·0,996^t0·t0^0,32 (17.3.2.1.2, Tabela 17.1) e o limite ℓ/250 com o vão
  efetivo ℓef = ℓ0 + Σ mín(t/2; 0,3h) (14.6.2.4) e o dobro do balanço (Tabela 13.3).
"""
from __future__ import annotations

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import els_grelha as eg
from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas import servico as sv
from estructo.vigas.entrada import ApoioViga, VigaEntrada, vaos_da_viga
from test_els_grelha_s4c import _oraculo, _proj
from test_solver_snapshot import E_C30, _grelha_v1

QP = cm.CombinacaoAnalise("QP1", cb.QUASE_PERMANENTE, (("Permanente", 1.0),))


def _entrada(comprimento, apoios, b=0.20, h=0.50, vid="V"):
    return VigaEntrada(vid, "V1", b, h, comprimento, tuple(apoios), tuple(vaos_da_viga(comprimento, apoios)))


def _resolvida(q, armadura=True):
    proj, ed = _proj()
    s = _grelha_v1(q=q)
    vigas = [b for b in s.barras if b.tipo == "grelha_viga"]
    arm = {b.id: eg.ArmaduraBarra(6e-4, 0.0, 0.04, 0.04) for b in vigas} if armadura else None
    r = eg.resolver(s, QP, proj, ed, arm)
    vid = next(o.elemento_id for o in vigas[0].origem if o.papel == "barra")
    return r, vid


def test_deformada_da_grelha_fissurada_bate_com_branson_a_mao():
    r, vid = _resolvida(50.0)
    d = sv.deformada_da_viga(r, vid, divisoes=4)
    delta, _, _ = _oraculo(50.0, 6e-4)
    assert d.s[0] == pytest.approx(0.0) and d.s[-1] == pytest.approx(4.0)
    assert d.valor(2.0) == pytest.approx(delta, rel=1e-6)
    assert d.valor(0.0) == pytest.approx(0.0, abs=1e-12) and d.valor(4.0) == pytest.approx(0.0, abs=1e-12)
    f, = sv.flechas(d, _entrada(4.0, [ApoioViga("P1", "PILAR", 0.0, 0.0), ApoioViga("P2", "PILAR", 4.0, 4.0)]),
                    t0=1.0)
    assert f.ai == pytest.approx(delta, rel=1e-6) and f.s_max == pytest.approx(2.0)
    assert f.ai_relativa == pytest.approx(f.ai_absoluta, rel=1e-12)
    xi1 = 0.68 * 0.996 * 1.0
    assert f.at == pytest.approx(delta * (1 + (2 - xi1)), rel=1e-6)
    assert f.lim == pytest.approx(4.0 / 250) and f.vao == pytest.approx(4.0)


def test_deformada_sem_fissurar_segue_a_elastica_ao_longo_do_eixo():
    q = 5.0                                                  # Ma = 10 kN·m < Mr: rigidez integral
    r, vid = _resolvida(q, armadura=False)
    assert all(v == pytest.approx(1.0) for v in r.fatores.values())
    d = sv.deformada_da_viga(r, vid, divisoes=4)
    ei, L = E_C30 * 0.20 * 0.50 ** 3 / 12, 4.0
    for s, w in zip(d.s, d.w):
        assert w == pytest.approx(q * s * (L ** 3 - 2 * L * s ** 2 + s ** 3) / (24 * ei), abs=1e-12)


def _deformada(f, s_max=10.0, n=401):
    xs = tuple(s_max * k / (n - 1) for k in range(n))
    return sv.Deformada("V", "QP1", xs, tuple(f(s) for s in xs))


def test_vao_com_apoio_recalcado_compara_absoluta_e_relativa_a_corda():
    """Dois vãos de 5 m entre centros (pilares de 20 cm, h = 50 cm): ℓef = 4,8 + 2·mín(0,10; 0,15) = 5,0 m.
    Deformada: recalque do apoio do meio de 6 mm (linear de 0 a 6 mm e de volta) mais a parábola 4·a·ξ(1 − ξ) com
    a = 10 mm em cada vão. Na corda, a relativa é a parábola (10 mm); a absoluta, no meio do vão, 3 + 10 = 13 mm, mas o
    máximo absoluto fica mais perto do apoio recalcado: w = 6ξ + 40ξ(1 − ξ) mm, máximo em ξ = 46/80."""
    apoios = [ApoioViga("P1", "PILAR", -0.1, 0.1), ApoioViga("P2", "PILAR", 4.9, 5.1),
              ApoioViga("P3", "PILAR", 9.9, 10.1)]
    ent = _entrada(10.0, apoios)

    def w(s):
        k = s / 5.0 if s <= 5.0 else (10.0 - s) / 5.0
        xi = s / 5.0 if s <= 5.0 else (s - 5.0) / 5.0
        return 0.006 * k + 0.040 * xi * (1 - xi)
    d = _deformada(w)
    f1, f2 = sv.flechas(d, ent, t0=1.0, rho_c={1: 0.004}, lim_den=250)
    xi_max = 46 / 80
    assert f1.vao == pytest.approx(5.0)
    assert f1.ai_relativa == pytest.approx(0.010, abs=1e-6)
    assert f1.ai_absoluta == pytest.approx(0.006 * xi_max + 0.040 * xi_max * (1 - xi_max), abs=1e-6)
    assert f1.ai == f1.ai_absoluta and f2.ai == pytest.approx(f1.ai, abs=1e-9)
    xi1 = 0.68 * 0.996 ** 1 * 1 ** 0.32
    assert f1.alpha_f == pytest.approx((2 - xi1) / (1 + 50 * 0.004))
    assert f2.alpha_f == pytest.approx(2 - xi1)                  # sem ρ′: ρ′ = 0
    assert f1.at == pytest.approx(f1.ai * (1 + f1.alpha_f))
    assert f1.lim == pytest.approx(5.0 / 250) and f1.ok is (f1.at <= 0.020)


def test_balanco_pelo_centro_do_apoio_e_limite_do_dobro():
    """Balanço de 2 m da ponta ao centro do pilar (t = 30 cm): ℓef = 1,85 + mín(0,15; 0,15) = 2,0 m, limite 2ℓ/250.
    Deformada: recalque uniforme de 2 mm mais 5 mm·(1 − s/2)² do lado da ponta livre: relativa 5 mm, absoluta 7 mm.
    Sem t0: ξ(t0) = 0 e αf = 2, com aviso."""
    apoios = [ApoioViga("P1", "PILAR", 1.85, 2.15), ApoioViga("P2", "PILAR", 6.85, 7.15)]
    ent = _entrada(7.0, apoios)
    d = _deformada(lambda s: 0.002 + (0.005 * (1 - s / 2.0) ** 2 if s < 2.0 else 0.0), s_max=7.0, n=701)
    bal = sv.flechas(d, ent)[0]
    assert bal.balanco and bal.s_ini == pytest.approx(0.0) and bal.s_fim == pytest.approx(2.0)
    assert bal.vao == pytest.approx(2.0)
    assert bal.ai_absoluta == pytest.approx(0.007) and bal.ai_relativa == pytest.approx(0.005)
    assert bal.alpha_f == pytest.approx(2.0) and bal.at == pytest.approx(0.021)
    assert bal.lim == pytest.approx(2 * 2.0 / 250) and not bal.ok
    assert any("D-290" in a for a in bal.avisos)


def test_contraflecha_e_limite_de_500():
    """Biapoiada de 6 m (apoios sem largura), parábola de 12 mm, t0 = 70 meses não vale (fora de 0 < t0 < 70).
    Com t0 = 3: ξ = 0,68·0,996³·3^0,32. ℓ/250 compensa a contraflecha; ℓ/500 tem teto de 10 mm e não compensa."""
    ent = _entrada(6.0, [ApoioViga("P1", "PILAR", 0.0, 0.0), ApoioViga("P2", "PILAR", 6.0, 6.0)])
    d = _deformada(lambda s: 0.048 * (s / 6) * (1 - s / 6), s_max=6.0, n=601)
    xi3 = 0.68 * 0.996 ** 3 * 3 ** 0.32
    at = 0.012 * (1 + 2 - xi3)
    f, = sv.flechas(d, ent, t0=3.0, contraflecha={1: 0.010})
    assert f.at == pytest.approx(at) and f.a_verif == pytest.approx(at - 0.010) and f.lim == pytest.approx(0.024)
    g, = sv.flechas(d, ent, t0=3.0, contraflecha={1: 0.010}, lim_den=500)
    assert g.a_verif == pytest.approx(at) and g.lim == pytest.approx(0.010)
    assert any("ℓ/500" in a for a in g.avisos)
    with pytest.raises(ValueError, match="70 meses"):
        sv.flechas(d, ent, t0=70.0)
    with pytest.raises(ValueError, match="Tabela 13.3"):
        sv.flechas(d, ent, lim_den=300)


def test_salto_na_emenda_conta_as_duas_faces_e_so_quase_permanente():
    """Deformada com estação repetida em s = 2 (salto de 20 para 4 mm): o pico de 20 mm entra na flecha. Uma
    deformada da combinação frequente é recusada (a fluência é da quase permanente)."""
    ent = _entrada(4.0, [ApoioViga("P1", "PILAR", 0.0, 0.0), ApoioViga("P2", "PILAR", 4.0, 4.0)])
    d = sv.Deformada("V", "QP1", (0.0, 1.0, 2.0, 2.0, 3.0, 4.0), (0.0, 0.005, 0.020, 0.004, 0.005, 0.0))
    f, = sv.flechas(d, ent, t0=1.0)
    assert f.ai_absoluta == pytest.approx(0.020) and f.ai_relativa == pytest.approx(0.020)
    assert f.s_max == pytest.approx(2.0)
    freq = sv.Deformada("V", "F1", d.s, d.w, (), cb.FREQUENTE)
    with pytest.raises(ValueError, match="quase permanente"):
        sv.flechas(freq, ent)
