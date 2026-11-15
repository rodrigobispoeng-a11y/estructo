"""Q.5b: B2, CEB-70 (`fundacoes.blocos.ceb70`), seções S1 e S2.

Fonte: CEB-FIP Bulletin 73 (1970), Apêndice 4 (tradução de T. A. Macedo, 2023). Oráculo: cálculo à mão em cada teste.
Flexão à mão pelo retângulo simplificado da NBR 6118:2023, 17.2.2 (λ = 0,8, αc = 0,85, fck ≤ 50 MPa):
  x = 1,25·d·(1 − √(1 − Md/(0,425·b·d²·fcd))),  As = Md/(fyd·(d − 0,4·x));  fcd = 25/1,4 MPa, fyd = 500/1,15 MPa.
Altura útil: d' = max(cobrimento, embutimento) + φ/2 = 0,05 + 0,0125 = 0,0625 → d = 0,80 − 0,0625 = 0,7375 m.
"""
import pytest

from estructo.fundacoes.blocos import ceb70
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import ForaDoDominio


def _bloco(estacas, contorno, h=0.80, pilar=0.40, inclinacao=0.0):
    return Bloco("B", tuple(contorno), h,
                 tuple(Estaca(f"E{i}", x, y, 0.40, inclinacao=inclinacao) for i, (x, y) in enumerate(estacas, 1)),
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(pilar, pilar)),), embutimento=0.05)


def _carga(N, pp=False):
    return Carregamento("U1", {"P1": Esforcos(N=N)}, com_peso_proprio=pp)


def _ret(ax, ay):
    return [(-ax, -ay), (ax, -ay), (ax, ay), (-ax, ay)]


def _s1(r, lado):
    return next(s for s in r.s1 if s.lado == lado)


def _s2(r, lado):
    return next(s for s in r.s2 if s.lado == lado)


QUATRO = [(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)]


def test_quatro_estacas_s1_com_altura_limitada_e_s2_na_face():
    """4 estacas ±0,6, bloco 1,90 × 1,90, pilar 0,40, Nd = 2000 → R = 500.
    S1 (+x): face 0,20, S1 = 0,20 − 0,15·0,40 = 0,14; M1 = 2·500·(0,60 − 0,14) = 460 kN·m.
    c = 0,60 − 0,20 = 0,40; 1,5·c = 0,60 < d = 0,7375 → d1 = 0,60; b1 = 1,90.
    x = 1,25·0,60·(1 − √(1 − 460/(0,425·1,9·0,36·17 857,1))) = 0,034001 m; As = 460/(434 782,6·(0,60 − 0,0136))
    = 18,042 cm². Simétrico: as quatro seções iguais.
    S2: borda da estaca 0,60 − 0,20 = 0,40 < 0,20 + d/2 = 0,569 → S2 na face (6.2.3); T2 = 2·500 = 1000;
    b2 = 0,40 + 0,7375 = 1,1375; d1 = 0,40 → h2 = min(0,7375; 0,60) = 0,60.
    Tm (6.3.2, hipótese da D-248, γb = 1,5): 1000·0,25/1,5·(1 − 0,40/(5·0,7375))·1,1375·0,60·√25
    = 166,6667·0,891525·0,6825·5 = 507,055 kN < T2 = 1000: não atende (aviso)."""
    r = ceb70.calcular(_bloco(QUATRO, _ret(0.95, 0.95)), _carga(2000.0))
    s = _s1(r, "+x")
    assert s.posicao == pytest.approx(0.14) and s.momento == pytest.approx(460.0, rel=1e-9)
    assert s.c == pytest.approx(0.40) and s.d == pytest.approx(0.60) and s.d_limitada
    assert s.largura == pytest.approx(1.90) and s.as_calc == pytest.approx(18.042, abs=1e-3)
    assert [x.as_calc for x in r.s1] == pytest.approx([18.042] * 4, abs=1e-3)
    assert r.as_x == pytest.approx(18.042, abs=1e-3) and r.as_y == pytest.approx(18.042, abs=1e-3)
    t = _s2(r, "−y")
    assert t.na_face and "menos de d/2" in t.motivo and t.posicao == pytest.approx(0.20)
    assert t.cortante == pytest.approx(1000.0) and t.b2 == pytest.approx(1.1375) and t.h2 == pytest.approx(0.60)
    assert t.c == pytest.approx(0.40) and t.limite == pytest.approx(507.055, abs=1e-3)
    assert not t.atende and t.taxa == pytest.approx(1000 / 507.05508, rel=1e-6) and "D-248" in t.hipotese
    assert any("D-248" in a for a in r.avisos) and any("S2 −y" in a and "Tm" in a for a in r.avisos)
    # 6.4, cortante local: (h1 + φ)/2 = (0,7375 + 0,40)/2 = 0,56875; borda a e = 0,95 − 0,60 = 0,35 do eixo da estaca
    # → b2' = 0,56875 + 0,35 = 0,91875 (hipótese conservadora da D-248); h2' = 0,7375;
    # Rm = 1000·0,12/1,5·0,91875·0,7375·√25 = 80·0,677578·5 = 271,03125 kN < R = 500: não atende nas quatro.
    assert [x.estaca for x in r.local] == ["E1", "E2", "E3", "E4"]
    assert all(x.limite == pytest.approx(271.03125, rel=1e-12) and x.b2 == pytest.approx(0.91875) and not x.atende
               for x in r.local)
    assert sum("(CEB-70, 6.4" in a for a in r.avisos) == 4 and r.local[0].taxa == pytest.approx(500 / 271.03125)
    assert any(a.startswith("Cortante local: Rm") for a in r.avisos)


def test_s2_a_meia_altura_util_e_peso_proprio_deduzido():
    """4 estacas ±1,0, bloco 2,70 × 2,70, pilar 0,30, Nd = 2000 e peso próprio (fator 1):
    W = 25·2,7²·0,8 = 145,8 → R = 500 + 36,45 = 536,45.
    S1 (+x) = 0,15 − 0,045 = 0,105; c = 0,85, 1,5·c = 1,275 > d → d1 = 0,7375.
    Peso além de S1: 25·0,8·1,245·2,7 = 67,23 kN, braço 1,245/2 → 41,8507 kN·m;
    M1 = 2·536,45·0,895 − 41,8507 = 918,3948 kN·m; x = 0,038799; As = 29,257 cm².
    S2: borda da estaca 0,80 > 0,15 + 0,36875 = 0,51875; c = 0,85 < 1,5·2,70: S2 a d/2 da face.
    T2 = 2·536,45 − 25·0,8·0,83125·2,7 = 1072,9 − 44,8875 = 1028,0125; b2 = 0,30 + 0,7375 = 1,0375;
    d1 = 1,0 − 0,51875 = 0,48125 → h2 = min(0,7375; 0,721875) = 0,721875.
    Tm = 1000·0,25/1,5·(1 − 0,85/(5·0,7375))·1,0375·0,721875·√25 = 166,6667·0,769492·0,748945·5 = 480,256 kN."""
    est = [(a / 0.6, b / 0.6) for a, b in QUATRO]                    # ±1,0
    r = ceb70.calcular(_bloco(est, _ret(1.35, 1.35), pilar=0.30), _carga(2000.0, pp=True))
    s = _s1(r, "+x")
    assert s.momento_peso == pytest.approx(41.8507, abs=1e-4) and s.momento == pytest.approx(918.3948, abs=1e-4)
    assert not s.d_limitada and s.as_calc == pytest.approx(29.257, abs=1e-3)
    t = _s2(r, "+x")
    assert not t.na_face and t.posicao == pytest.approx(0.51875)
    assert t.cortante == pytest.approx(1028.0125, abs=1e-4)
    assert t.b2 == pytest.approx(1.0375) and t.d1 == pytest.approx(0.48125) and t.h2 == pytest.approx(0.721875)
    assert t.limite == pytest.approx(480.256, abs=1e-3) and not t.atende


def test_limite_tm_reproduz_o_exemplo_do_tradutor():
    """Forma do Tm conferida no exemplo resolvido do tradutor do apêndice: Macedo (2022), dissertação, eq. 6.25, p. 62:
    Vd,lim = 0,25·(1 − 0,5/(5·0,9))·(0,2 + 0,9)·0,9·√25·10³ = 1100 kN, com √fcd (fcd = 25 MPa, sem γc fora da raiz).
    Com γc = 1 e fck = 25 a função dá o mesmo número; a hipótese adotada (D-248) põe γb = 1,5 fora da raiz de fck,
    o que dá menos: 0,166667·0,888889·0,99·5,916080 = 867,69 kN para o fck = 35 do exemplo (contra os 1100 dele)."""
    assert ceb70.limite_tm(1.1, 0.9, 0.5, 0.9, fck=25.0, gama_c=1.0) == pytest.approx(1100.0, rel=1e-12)
    assert ceb70.limite_tm(1.1, 0.9, 0.5, 0.9, fck=35.0) == pytest.approx(867.69, abs=1e-2)
    assert ceb70.limite_tm(1.0, 1.0, 6.0, 1.0, fck=25.0) == 0.0          # c > 5·d: fator limitado a zero
    nula = ceb70.SecaoS2("+x", 0.0, True, "", (), 0.0, 1.0, 1.0, 0.5, 6.0, 0.0)
    assert nula.taxa == 0.0 and nula.atende                               # sem demanda e sem limite


def test_duas_estacas_um_quinto_e_sem_s2():
    """2 estacas ±0,6 em y = 0, bloco 1,90 × 0,60, pilar 0,30, Nd = 1000 → R = 500.
    x: S1 = 0,105; M1 = 500·0,495 = 247,5; c = 0,45 → d1 = min(0,7375; 0,675) = 0,675; b1 = 0,60;
    x = 0,051925; As = 8,7011 cm². y: nenhuma estaca além da face → M = 0 e As_y = As_x/5 = 1,7402 cm² (3.2).
    c = 0,45 ≥ ht/2 = 0,40: dentro do campo. Duas estacas: sem S2 (6.4)."""
    r = ceb70.calcular(_bloco([(-0.6, 0.0), (0.6, 0.0)], _ret(0.95, 0.30), pilar=0.30), _carga(1000.0))
    s = _s1(r, "−x")
    assert s.momento == pytest.approx(247.5) and s.d == pytest.approx(0.675) and s.largura == pytest.approx(0.60)
    assert r.as_x == pytest.approx(8.7011, abs=1e-4)
    assert r.as_y_calc == 0.0 and r.as_y == pytest.approx(8.7011 / 5, abs=1e-4)
    assert r.s2 == () and r.local == ()                       # 6.4 não vale para duas estacas


def test_bloco_alongado_poe_s2_na_face():
    """3 estacas em x = −1,4, 0 e 1,4, bloco 3,60 × 0,70, pilar 0,50, Nd = 1500 → R = 500. Lado +x: face 0,25; a
    estaca central (borda 0,20) fica toda sob o pilar; borda da de 1,4: 1,2 > 0,25 + 0,369 (nenhuma perto);
    c = 1,15 > 1,5·0,70 = 1,05: alongado (6.2.2), S2 na face 0,25; só a estaca de 1,4 fica além: T2 = 500."""
    est = [(-1.4, 0.0), (0.0, 0.0), (1.4, 0.0)]
    r = ceb70.calcular(_bloco(est, _ret(1.8, 0.35), pilar=0.50), _carga(1500.0))
    t = _s2(r, "+x")
    assert t.na_face and t.motivo == "bloco alongado" and t.posicao == pytest.approx(0.25) and t.cortante == pytest.approx(500.0, rel=1e-6)


def test_campo_de_aplicacao():
    """Volumétrico: estacas ±0,3 com pilar 0,40 → c = 0,10 < 0,40 em todas as direções (recusa).
    Viga ou placa: estacas ±2,0 com h = 0,80 → c = 1,80 > 1,60 (aviso)."""
    with pytest.raises(ForaDoDominio, match="volumétrico"):
        ceb70.calcular(_bloco([(a / 2, b / 2) for a, b in QUATRO], _ret(0.6, 0.6)), _carga(1000.0))
    r = ceb70.calcular(_bloco([(a / 0.3, b / 0.3) for a, b in QUATRO], _ret(2.3, 2.3)), _carga(1000.0))
    assert sum("fora do campo" in a for a in r.avisos) == 4
    with pytest.raises(ForaDoDominio, match="inclinada"):
        ceb70.calcular(_bloco(QUATRO, _ret(0.95, 0.95), inclinacao=5.0), _carga(1000.0))


def test_cortante_local_sem_corte_da_borda():
    """6.4 com a estaca longe da borda: 4 estacas ±0,6 num bloco 3,0 × 3,0 (borda a 0,90 > 0,56875 do eixo) →
    b2' = 0,7375 + 0,40 = 1,1375; Rm = 80·1,1375·0,7375·5 = 335,5625 kN."""
    r = ceb70.calcular(_bloco(QUATRO, _ret(1.5, 1.5)), _carga(2000.0))
    assert all(x.b2 == pytest.approx(1.1375) and x.limite == pytest.approx(335.5625, rel=1e-12) for x in r.local)
