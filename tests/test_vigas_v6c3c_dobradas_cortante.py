"""V.6c3c: barras dobradas da cortante junto aos apoios (D47 do VigaCalc, 17.4.1.1.3, 17.4.2.2, 18.3.3.3).

Oráculo à mão (biapoiada de 5 m entre centros, pilares de 20 cm, 20 × 50, C25, CA-50, estribo φ5 vertical,
modelo I, q = 60 kN/m; 2 φ12,5 por plano a 45°):
- d = 50 − (2,5 + 0,5 + 0,625) = 46,375 cm; VSd na face = 60·(2,5 − 0,1) = 144 kN;
- fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa; Vc0 = 0,6·fctd·bw·d = 71,37 kN (17.4.2.2); Vsw = 72,63 kN;
- estribos sem dobradas: Asw/s = Vsw/(0,9·d·fywd) = 72,63/(0,9·46,375·43,48) = 0,0400 cm²/cm;
  mínima 0,2·fctm/fywk·bw = 0,2·2,565/500·20 = 0,0205 cm²/cm (17.4.1.1.1);
- dobradas: s = 0,6·d·(1 + cotg 45°) = 55,65 → 55,5 cm (18.3.3.3.2); fywd = 0,7·43,48 = 30,43 kN/cm² (17.4.2.2);
  Vsb = (2·1,2272/55,5)·0,9·d·fywd·(sen 45° + cos 45°) = 79,5 kN, aproveitado no máximo 60 %·Vsw = 43,58 kN
  (17.4.1.1.3); os estribos ficam com 72,63 − 43,58 = 29,05 kN → 0,0160 cm²/cm < mínima: vale a mínima;
- capacidade dos estribos reduzidos: Vc0 + 0,0205·0,9·d·fywd = 71,37 + 37,24 = 108,6 kN;
- |VSd| a u da face = 60·(2,4 − u): cabe nos estribos a partir de u = 0,59 m: planos a cada 0,555 m, n = 2
  (alcance 1,11 m), nos dois apoios.
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga

D = 50 - 3.625
FCTD = 0.7 * 0.3 * 25 ** (2 / 3) / 1.4 / 10            # kN/cm²
VC0 = 0.6 * FCTD * 20 * D
FYWD = 50 / 1.15
BRACO = 0.9 * D * FYWD
ASW_MIN = 0.2 * 0.3 * 25 ** (2 / 3) / 500 * 20


def _res(q=60.0, **k):
    return dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(q, 5.0),)), _par(**k))


def test_oraculo_numerico():
    assert VC0 == pytest.approx(71.37, abs=0.01) and (144 - VC0) / BRACO == pytest.approx(0.0400, abs=1e-4)
    assert ASW_MIN == pytest.approx(0.0205, abs=1e-4)


def test_dobradas_reduzem_os_estribos_ate_a_minima_e_planos():
    sem = _res().cortante[0]
    com = _res(dobradas=True).cortante[0]
    assert sem.cortante.asw == pytest.approx((144 - VC0) / BRACO, rel=1e-3)
    dob = com.dobradas
    assert dob.s == 55.5 and dob.fywd == pytest.approx(0.7 * FYWD, rel=1e-9)
    vsb = 2 * math.pi * 1.25 ** 2 / 4 / 55.5 * 0.9 * D * 0.7 * FYWD * math.sqrt(2)
    assert dob.vsb == pytest.approx(vsb, rel=1e-6) and dob.vsb_util == pytest.approx(0.6 * (144 - VC0), rel=1e-3)
    # estribos reduzidos, na mínima: espaçamento maior que sem as dobradas
    assert com.estribos.s > sem.estribos.s
    v_est = VC0 + ASW_MIN * BRACO
    assert v_est == pytest.approx(108.6, abs=0.1)
    assert [(p.apoio, p.lado, p.planos) for p in com.planos] == [("P1", 1, 2), ("P2", -1, 2)]
    for p in com.planos:
        assert p.alcance == pytest.approx(1.11) and p.ok and p.v_face == pytest.approx(144, rel=2e-3)
        assert p.v_estribos == pytest.approx(v_est, rel=1e-3)


def test_sem_esforco_ou_na_minima_ficam_de_fora():
    """q = 20 kN/m: VSd = 48 kN ≤ Vc0, as dobradas ficam de fora com aviso."""
    r = _res(q=20.0, dobradas=True)
    assert r.cortante[0].dobradas is None and r.cortante[0].planos == ()
    assert any("Barras dobradas" in a for a in r.avisos)


def test_pecas_no_desenho():
    """Peças dos planos (q = 60 kN/m, vão livre de 0,1 a 4,9 m, ponta da viga a 0,1 m do eixo menos o cobrimento):
    - y de baixo = 2,5 + 0,5 + 1,25/2 = 3,625 cm, de cima 46,375 cm; z = 42,75 cm, projeção a 45° = 0,4275 m;
    - plano i com o meio do inclinado a 0,1 + (i + ½)·0,555 m: dobra de cima em 0,3775 − 0,21375 = 0,16375 m;
    - ℓb de baixo (boa aderência) = 1,25/4·434,8/(2,25·1,2825) = 47,09 cm; de cima (má, ×0,7 em fbd) = 67,27 cm;
    - plano 1 de P1: até a ponta (−0,1 + 0,025 m) cabem ⌊26,375 − 2,5⌋ = 23 cm retos, com gancho a 90° de perna
      mínima 8φ + D/2 + φ = 11,5·1,25 = 14,4 → 15 cm (9.4.2.3, D = 5φ); o reto tem de chegar a ℓb,nec (18.3.3.3.1):
      cobrimento lateral 2,5 + 0,5 = 3,0 cm < 3φ = 3,75 cm, α = 1 (9.4.2.5), ℓb,nec = 67,27 cm > 23: aviso;
      plano 2 tem o ℓb inteiro em cima."""
    from estructo.vigas import armacao as am
    arm = am.armar_viga(_res(dobradas=True))
    # por apoio e, em cada um, do plano mais perto da face (mais longe do meio do vão, 2,5 m) para dentro
    p1a, p1b, p2a, p2b = sorted(arm.dobradas_cortante, key=lambda d: (d.apoio, -abs(d.s_sup - 2.5)))
    lb_inf = 1.25 / 4 * FYWD * 10 / (2.25 * FCTD * 10)
    lb_sup = lb_inf / 0.7
    assert lb_inf == pytest.approx(47.09, abs=0.01) and lb_sup == pytest.approx(67.27, abs=0.01)
    for d in (p1a, p1b, p2a, p2b):
        assert d.qtd == 2 and d.y_inf == pytest.approx(3.625) and d.y_sup == pytest.approx(46.375)
        assert abs(d.s_inf - d.s_sup) == pytest.approx(0.4275) and d.reto_inf == pytest.approx(lb_inf, rel=1e-3)
        assert d.inclinado == pytest.approx(42.75 * math.sqrt(2))
    assert (p1a.s_sup, p1a.s_inf) == pytest.approx((0.16375, 0.59125))
    assert (p1a.reto_sup, p1a.gancho_sup) == (23, 15) and p1a.sentido == 1
    assert p1b.s_sup == pytest.approx(0.16375 + 0.555) and p1b.reto_sup == pytest.approx(lb_sup, rel=1e-3)
    assert p1b.gancho_sup == 0
    assert p2a.sentido == -1 and p2a.s_sup == pytest.approx(5.0 - 0.16375) and p2a.gancho_sup == 15
    assert p1a.comprimento == math.ceil(23 + 42.75 * math.sqrt(2) + lb_inf + 15) == 146
    pts = p1a.pontos()
    assert pts[0] == pytest.approx((0.16375 - 0.23, 46.375 - 15)) and pts[-1][1] == pytest.approx(3.625)
    # cada forma aparece nos dois apoios (2 × 2 barras), entre as barras e os estribos na tabela
    pos = {p.comprimento_cm: p for p in arm.posicoes() if p.marca == arm.marca(p1a) or p.marca == arm.marca(p1b)}
    assert pos[p1a.comprimento].quantidade == 4 and pos[p1b.comprimento].quantidade == 4
    assert all(arm.marca(p1a) < arm.marca(e) for e in arm.estribos)
    assert any("planos de 2 Ø12,5 dobradas junto a P1" in c[0] for c in arm.comprimentos)
    avisos = [a for a in arm.avisos if a.startswith("Barras dobradas junto a")]
    assert len(avisos) == 2 and all("23 cm retos" in a and "67,3 cm" in a and "α = 1" in a for a in avisos)


def test_gancho_com_alfa_07_quando_o_cobrimento_lateral_passa_de_3phi():
    """φ10: 3φ = 3,0 cm ≤ 2,5 + 0,5 cm, α = 0,7 (9.4.2.5). y de cima = 50 − 3,5 = 46,5 cm (má aderência):
    ℓb = 1,0/4·434,8/(0,7·2,25·1,2825) = 53,81 cm, ℓb,nec = 0,7·53,81 = 37,67 cm; o plano 1 tem ⌊(0,1625 + 0,075)·100⌋
    = 23 cm retos (meio do inclinado a 0,3775 m, projeção 0,43 m), ainda curto: aviso com α = 0,7; perna
    11,5·1,0 = 11,5 → 12 cm."""
    from estructo.vigas import armacao as am
    arm = am.armar_viga(_res(dobradas=True, phi_dob=10.0))
    lb = 1.0 / 4 * FYWD * 10 / (0.7 * 2.25 * FCTD * 10)
    assert lb == pytest.approx(53.81, abs=0.01)
    p1 = min(arm.dobradas_cortante, key=lambda d: d.s_sup)
    assert p1.s_sup == pytest.approx(0.1625) and (p1.reto_sup, p1.gancho_sup) == (23, 12)
    [a] = [a for a in arm.avisos if a.startswith("Barras dobradas junto a P1")]
    assert "37,7 cm" in a and "α = 0,7 com gancho" in a


def test_planos_que_nao_alcancam_deixam_os_estribos_inteiros():
    """Carga concentrada de 290 kN no meio do vão: VSd = 145 kN constante em cada metade (até 2,4 m da face).
    Estribos reduzidos resistem 108,6 kN (ver o oráculo acima); os planos a 0,555 m vão no máximo até
    ⌊2,4/0,555⌋·0,555 = 2,22 m, e de 2,22 a 2,40 m a cortante passaria: as dobradas saem e os estribos ficam com
    Asw/s = (145 − 71,37)/(0,9·d·fywd) = 0,0406 cm²/cm, os mesmos de sem dobradas."""
    xs = [i * 0.05 for i in range(101)]
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(145 * min(x, 5 - x) for x in xs),
                        tuple(145.0 if x < 2.5 else -145.0 for x in xs))
    r = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (diag,)), _par(dobradas=True))
    sem = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (diag,)), _par())
    t = r.cortante[0]
    assert t.dobradas is None and t.planos == ()
    assert t.cortante.asw == pytest.approx((145 - VC0) / BRACO, rel=1e-3) == sem.cortante[0].cortante.asw
    assert t.estribos.s == sem.cortante[0].estribos.s
    assert any("não chegam até onde a cortante cabe" in a and "108,6 kN" in a for a in r.avisos)


def test_detalhe_com_dobradas_da_cortante_nao_quebra():
    """P.4e3d2e3 (24/11/2026): o detalhe da viga com dobradas da cortante quebrava na rebatida (esperava a forma de
    6 pontos da dobrada de suspensão). Cada trecho rebatido leva o valor dele: 4 planos de reto + inclinado + reto
    (+ gancho), e a chamada «n Nk ø φ C=…» de cada plano."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.vigas import armacao as am
    r = _res(dobradas=True)
    arm = am.armar_viga(r)
    doc = vd.documento(r, arm, "V1")
    textos = [o.anotacao.texto for o in doc.objetos if getattr(o.anotacao, "tipo", "") == "Texto"]
    for d in arm.dobradas_cortante:
        assert f"C={d.comprimento}" in textos
