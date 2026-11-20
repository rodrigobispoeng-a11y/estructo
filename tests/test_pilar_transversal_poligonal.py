"""U.10b2f: cortante e torção na L, na U e na vazada (17.4, 17.5.1.4.2, 17.5.1.4.3, 17.7.2; D-303).

Oráculo: cálculo à mão abaixo, passo a passo, com as fórmulas da norma (sem usar o código).
Dados comuns: fck = 30 MPa, γc = 1,4, CA-50 (fywd = 500/1,15 = 434,78 MPa), c = 3 cm, φt = 5 mm, φℓ = 10 mm,
c1 = 0,030 + 0,005 + 0,005 = 0,040 m. fcd = 21 428,57 kPa, αv2 = 1 − 30/250 = 0,88.
"""
import pytest

from estructo.pilares.transversal import SolicitacaoTransversal, estribo_do_lance
from estructo.pilares.transversal_poligonal import (
    geometria_transversal,
    transversal_poligonal,
)

REL = 1e-3


def test_l_com_cortante_e_torcao_pela_seccao_composta():
    # L 60 × 60 com pernas de 20 cm. Vy = 200 kN, N = 600 kN, Mx,máx = 80 kN·m, TSd = 10 kN·m.
    geo = geometria_transversal("L", 0.6, 0.6, 0.2, 0.2)
    assert (geo.bw_x, geo.bw_y) == (0.2, 0.2)
    sol = SolicitacaoTransversal("C1", n=600.0, vx=0.0, vy=200.0, t=10.0, mx_max=80.0, my_max=0.0)
    r = transversal_poligonal(sol, geo, phi_t=5.0, phi_l=10.0, cobrimento=0.03, fck=30.0)
    # 17.5.1.4.2: R1 = 20 × 60 → a³b = 0,2³·0,6 = 0,0048; R2 = 20 × 40 → 0,2³·0,4 = 0,0032; Σ = 0,008
    #   T1 = 10·0,0048/0,008 = 6 kN·m; T2 = 10·0,0032/0,008 = 4 kN·m
    # R1: A/u = 0,12/1,6 = 0,075 < 2·c1 = 0,08 → he = 0,075, Ae pelos eixos de canto (0,6 − 0,08)·(0,2 − 0,08)
    #   = 0,52·0,12 = 0,0624 m²; TRd2 = 0,5·0,88·21 428,57·0,0624·0,075 = 44,126 kN·m;
    #   A90/s = 6/(2·0,0624·434 782,6) = 1,1058 cm²/m
    # R2: A/u = 0,08/1,2 = 0,06667 < 0,08 → he = 0,06667, Ae = 0,32·0,12 = 0,0384 m²;
    #   TRd2 = 0,5·0,88·21 428,57·0,0384·0,06667 = 24,137 kN·m; A90/s = 4/(2·0,0384·434 782,6) = 1,1979 cm²/m
    t1, t2 = r.torcoes
    assert t1.tsd == pytest.approx(6.0, rel=REL) and t2.tsd == pytest.approx(4.0, rel=REL)
    assert t1.trd2 == pytest.approx(44.126, rel=REL) and t2.trd2 == pytest.approx(24.137, rel=REL)
    assert t1.a90_s * 1e4 == pytest.approx(1.1058, rel=REL) and t2.a90_s * 1e4 == pytest.approx(1.1979, rel=REL)
    assert r.torcao is t2                                          # o retângulo de maior A90/s governa o ramo
    # Vy pela perna vertical: bw = 0,20 m, altura 0,60, d = 0,60 − 0,04 = 0,56 m
    #   VRd2 = 0,27·0,88·21 428,57·0,2·0,56 = 570,24 kN
    #   fct,m = 0,3·30^(2/3) = 2,8965 MPa; fctd = 0,7·2896,5/1,4 = 1448,2 kPa; Vc0 = 0,6·1448,2·0,2·0,56 = 97,32 kN
    #   M0 = N0·W/Ac da L real (17.4.2.2), N0 = 600/1,5 = 400 kN. Centroide: (0,12·0,1 + 0,08·0,4)/0,20 = 0,22 m da
    #   base; Ix = 0,6·0,2³/12 + 0,12·0,12² + 0,2·0,4³/12 + 0,08·0,18² = 0,0057867 m⁴; W/Ac no topo (0,38 m) =
    #   0,0057867/0,38/0,20 = 0,076140 m (na base 0,13152; vale o menor) → M0 = 30,456 kN·m
    #   Vc = 97,32·(1 + 30,456/80) = 134,37 kN (≤ 2·Vc0)
    #   Asw/s = (200 − 134,37)/(0,9·0,56·434 782,6) = 2,9949 cm²/m; mínimo 0,2·2,8965/500·0,2 = 2,3172 cm²/m
    assert geo.w_ac_y == pytest.approx(0.076140, rel=REL)
    assert r.cortante_y.vrd2 == pytest.approx(570.24, rel=REL)
    assert r.cortante_y.vc == pytest.approx(134.37, rel=REL)
    assert r.cortante_y.asw_s_calc * 1e4 == pytest.approx(2.9949, rel=REL)
    assert not r.cortante_y.dispensa_minimo                        # D-303: o mínimo vale sempre
    # ramo: máx(2,9949/2 + 1,1979; 2,3172/2) = 2,6954 cm²/m; interação 200/570,24 + 4/24,137 = 0,5164
    assert r.por_ramo_y * 1e4 == pytest.approx(2.6954, rel=REL)
    assert r.interacao_y == pytest.approx(0.5164, rel=REL)
    # Vx = 0: o ramo fica com A90/s e o mínimo; interação só com a torção
    assert r.interacao_x == pytest.approx(4.0 / 24.137, rel=REL)
    # Asl total = soma dos dois retângulos (17.5.1.4.2)
    assert r.asl_torcao == pytest.approx(t1.asl_total + t2.asl_total)


def test_vazada_pela_parede_real_e_almas_externas():
    # vazada 60 × 60 com paredes de 12 cm, TSd = 20 kN·m (17.5.1.4.3)
    #   A/u da cheia = 0,36/2,4 = 0,15 m; parede real 0,12 → he = 0,12 m
    #   linha de Ae a m = máx(0,12; 0,12; 0,08) = 0,12 das faces: lados 0,48 → Ae = 0,2304 m², ue = 1,92 m
    #   TRd2 = 0,5·0,88·21 428,57·0,2304·0,12 = 260,68 kN·m; A90/s = 20/(2·0,2304·434 782,6) = 0,99826 cm²/m
    geo = geometria_transversal("vazada", 0.6, 0.6, 0.12, 0.12)
    assert (geo.bw_x, geo.bw_y) == (0.24, 0.24)                    # soma das almas mais externas
    sol = SolicitacaoTransversal("C1", n=600.0, vx=0.0, vy=0.0, t=20.0, mx_max=0.0, my_max=0.0)
    r = transversal_poligonal(sol, geo, phi_t=5.0, phi_l=10.0, cobrimento=0.03, fck=30.0)
    (t,) = r.torcoes
    assert t.he == pytest.approx(0.12) and t.ae == pytest.approx(0.2304) and t.ue == pytest.approx(1.92)
    assert t.trd2 == pytest.approx(260.68, rel=REL)
    assert t.a90_s * 1e4 == pytest.approx(0.99826, rel=REL)


def test_u_almas_e_estribo_do_lance():
    # U 60 × 50, abas de 15 cm e alma de 20 cm: Vx pela alma (bw = 0,20), Vy pelas duas abas (bw = 0,30);
    # retângulos da torção: alma 60 × 20 e duas abas 15 × 30
    geo = geometria_transversal("U", 0.6, 0.5, 0.15, 0.2)
    assert (geo.bw_x, geo.bw_y) == (0.2, 0.3)
    assert geo.retangulos == ((0.6, 0.2), (0.15, 0.3), (0.15, 0.3))
    sol = SolicitacaoTransversal("C1", n=500.0, vx=80.0, vy=80.0, t=5.0, mx_max=50.0, my_max=50.0)
    est = estribo_do_lance([sol], b=0.6, h=0.5, phi_l=10.0, cobrimento=0.03, fck=30.0, bitolas_t=(5.0, 6.3),
                           menor_dimensao=geo.menor,
                           transversal=lambda s, phi_t: transversal_poligonal(s, geo, phi_t=phi_t, phi_l=10.0,
                                                                               cobrimento=0.03, fck=30.0))
    assert est.ok and est.phi_t is not None
    # φt ≤ bmín/10 = 15 mm e s ≤ mín(200; bmín = 150; 12·10 = 120) da 18.4.3
    assert est.s <= 120.0
    assert len(est.combinacoes[0].torcoes) == 3
    assert est.asl_torcao == pytest.approx(sum(t.asl_total for t in est.combinacoes[0].torcoes))


def test_forma_desconhecida():
    with pytest.raises(ValueError):
        geometria_transversal("Z", 0.6, 0.6, 0.2, 0.2)


def test_desconto_da_asl_de_torcao_por_parte_na_l():
    """U.10b2g (17.7.1.2): na L 60 × 60 de pernas de 20, caixas no sistema do centroide (0,22 m da base e da face
    esquerda, ver o teste da L acima): perna de baixo x ∈ [−0,22; 0,38], y ∈ [−0,22; −0,02]; perna da esquerda
    x ∈ [−0,22; −0,02], y ∈ [−0,22; 0,38]. Barras φ12,5 (1,2272 cm²) com d = 0,04 m da face:
      A (−0,18; −0,18) canto comum; B (0,34; −0,18) e C (0,34; −0,06) na ponta da perna de baixo;
      D (−0,18; 0,34) e E (−0,06; 0,34) na ponta da perna da esquerda; F (−0,06; −0,06) no canto reentrante.
    Perna de baixo: A, B, C, F; perna da esquerda: A, D, E, F. Área por Δu (17.5.1.6), com Δu no contorno do
    retângulo dos eixos das barras da parte (Ae pelas barras de canto), metade dos trechos às vizinhas (coordenadas
    da caixa, d = 0,04 da face):
      de baixo, retângulo 0,04–0,56 × 0,04–0,16 (ue = 1,28): A(0,04; 0,04) → B(0,56; 0,04) → C(0,56; 0,16) →
        F(0,16; 0,16) → A pelo canto (0,04; 0,16): trechos 0,52; 0,12; 0,40; 0,12 + 0,12 = 0,24;
        Δu: A = (0,24 + 0,52)/2 = 0,38; B = 0,32; C = 0,26; F = 0,32;
      da esquerda, retângulo 0,04–0,16 × 0,04–0,56 (ue = 1,28): A → (0,16; 0,04) → F(0,16; 0,16): 0,24; F → E(0,16;
        0,56): 0,40; E → D(0,04; 0,56): 0,12; D → A: 0,52; Δu: A = 0,38; F = 0,32; E = 0,26; D = 0,32.
    Asl = 2,0 cm² na de baixo e 1,2 cm² na da esquerda; φ12,5 = 1,227185 cm²:
      A: 1,227185 − 2,0·0,38/1,28 − 1,2·0,38/1,28 = 0,2772;  B: − 2,0·0,32/1,28 → 0,7272;
      C: − 2,0·0,26/1,28 → 0,8209;  D: − 1,2·0,32/1,28 → 0,9272;  E: − 1,2·0,26/1,28 → 0,9834;
      F: − 2,0·0,32/1,28 − 1,2·0,32/1,28 → 0,4272.
    (Na 1ª versão do item a Asl saía em partes iguais por barra; o revisor mostrou que isso não segue a 17.5.1.6 e
    deixa a barra A, a de maior Δu, pagar menos: a hipótese mudou, e o oráculo com ela.)"""
    import math

    from estructo.concreto.secao import Aco, Barra, Concreto, SecaoConcreto
    from estructo.pilares.transversal_poligonal import secao_sem_torcao_poligonal

    geo = geometria_transversal("L", 0.6, 0.6, 0.2, 0.2)
    assert geo.caixas[0] == pytest.approx((-0.22, -0.22, 0.38, -0.02))
    assert geo.caixas[1] == pytest.approx((-0.22, -0.22, -0.02, 0.38))
    pts = [(-0.18, -0.18), (0.34, -0.18), (0.34, -0.06), (-0.18, 0.34), (-0.06, 0.34), (-0.06, -0.06)]
    sec = SecaoConcreto(Concreto(30.0), [[(0, 0), (1, 0), (1, 1)]], [], [Barra(x, y, 12.5, Aco()) for x, y in pts])
    nova = secao_sem_torcao_poligonal(sec, geo.caixas, (2.0e-4, 1.2e-4))
    areas = [math.pi * (b.bitola_mm / 1000.0) ** 2 / 4.0 * 1e4 for b in nova.barras]
    assert areas == pytest.approx([0.2772, 0.7272, 0.8209, 0.9272, 0.9834, 0.4272], abs=1e-4)
    with pytest.raises(ValueError, match="consome"):
        secao_sem_torcao_poligonal(sec, geo.caixas, (6.0e-4, 1.0e-4))
