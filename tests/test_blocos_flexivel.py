"""Q.7: bloco flexível sob vários pilares e sobre um número qualquer de estacas (`blocos.flexivel`, modelo sólido R5).

Oráculos (cálculo à mão, abaixo):
1. Momento negativo entre dois pilares: estática da parte além do corte com as reações do modelo, e As pela flexão
   simples escrita aqui (17.2.2: λx = d − √(d² − 2M/(σcd·b)), As = M/(fyd·(d − λx/2)), σcd = 0,85·fcd).
2. Punção do pilar (NBR 6118:2023, 19.5.2.1 e 19.5.2.2): u = perímetro do pilar (C) e u = 2(C1 + C2) + 2π·2d (C′),
   τ = F/(u·d) + K·M/(Wp·d), Wp = C1²/2 + C1·C2 + 4·C2·d + 16·d² + 2π·d·C1, K = 0,60 (C1/C2 = 1, Tabela 19.2).
3. Estaca cortada ao meio pelo C′: desconta metade da reação (simetria da reta do contorno).
4. Cortante na face (CEB-70, item 6): S2 na face (estaca a menos de d/2), b2 = b + d, h2 = mín(d; 1,5·d1),
   Tm = 0,25/1,5·(1 − c/(5d))·b2·h2·√fck (D-248), cortante total do corte = estática.
"""
import math

import pytest

from estructo.fundacoes.blocos import flexivel as fl
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


def _b6():
    """4,60 × 2,20 × 0,90, 6 estacas ø40 (k = 2·10⁵ kN/m) em x = −1,8; 0; 1,8 e y = ±0,6; P1 e P2 40 × 40 sobre as
    estacas das pontas: a estaca do meio empurra o bloco para cima entre os pilares (momento negativo)."""
    est = tuple(Estaca(f"E{i}", x, y, 0.40, rigidez_axial=2e5)
                for i, (x, y) in enumerate([(x, y) for y in (-0.6, 0.6) for x in (-1.8, 0.0, 1.8)], 1))
    return Bloco("B6", ((-2.3, -1.1), (2.3, -1.1), (2.3, 1.1), (-2.3, 1.1)), 0.90, est,
                 (PilarNoBloco("P1", -1.8, 0.0, retangulo(0.40, 0.40)),
                  PilarNoBloco("P2", 1.8, 0.0, retangulo(0.40, 0.40))), fck=30.0)


@pytest.fixture(scope="module")
def r6():
    return fl.calcular(_b6(), Carregamento("c", {"P1": Esforcos(N=1500.0), "P2": Esforcos(N=1500.0)}))


def test_momento_negativo_entre_pilares(r6):
    """Corte x = 0,20 (linha da malha na borda da estaca E2, que fica toda do lado negativo), parte x > 0,20:
    estacas E3 e E6 (x = 1,8, braço 1,60), pilar P2 (1500 kN, braço 1,60), peso 25·2,2·0,9·2,1 = 103,95 kN no
    centroide x = 1,25 (braço 1,05): M = 2·R3·1,60 − 1500·1,60 − 103,95·1,05 (negativo, traciona o topo)."""
    R3 = r6.solido.reacoes["E3"][2]
    assert r6.solido.reacoes["E6"][2] == pytest.approx(R3, rel=1e-6)
    M = 2 * R3 * 1.60 - 1500.0 * 1.60 - 103.95 * 1.05
    assert M < 0
    s = next(s for s in r6.secoes if s.eixo == "x" and abs(s.posicao - 0.20) < 1e-6)
    assert s.M == pytest.approx(M, rel=1e-3)
    b, h = 2.2, 0.9
    d = h - 0.05 - 0.01                                   # topo: cobrimento + ø20/2
    scd = 0.85 * 30 / 1.4 * 1000
    lx = d - math.sqrt(d * d - 2 * abs(M) / (scd * b))
    As = abs(M) / (500 / 1.15 * 1000 * (d - lx / 2))
    assert s.armadura.As == pytest.approx(As, rel=1e-3)          # mesma tolerância do M
    # D-650 a) (Eng. Rodrigo, 27/11/2026): |M| < Md,mín = 0,8·(2,2·0,9²/6)·1,3·2,8965·1000 = 894,7 kN·m (17.3.5.2.1):
    # a seção não fissura, sem armadura superior de flexão (fica a pele)
    assert abs(M) < 894.7
    assert r6.direcoes["x"].superior is None and r6.direcoes["x"].as_sup == 0.0


def test_momento_negativo_acima_do_md_min():
    """O mesmo corte com 4000 kN em cada pilar: M = 2·R3·1,60 − 4000·1,60 − 103,95·1,05, |M| > 894,7 kN·m (Md,mín à
    mão, acima): armadura superior pelo momento, As à mão como no teste anterior."""
    r = fl.calcular(_b6(), Carregamento("c", {"P1": Esforcos(N=4000.0), "P2": Esforcos(N=4000.0)}))
    R3 = r.solido.reacoes["E3"][2]
    M = 2 * R3 * 1.60 - 4000.0 * 1.60 - 103.95 * 1.05
    assert M < -894.7
    s = next(s for s in r.secoes if s.eixo == "x" and abs(s.posicao - 0.20) < 1e-6)
    assert s.M == pytest.approx(M, rel=1e-3)
    d = 0.9 - 0.05 - 0.01
    scd = 0.85 * 30 / 1.4 * 1000
    lx = d - math.sqrt(d * d - 2 * abs(M) / (scd * 2.2))
    As = abs(M) / (500 / 1.15 * 1000 * (d - lx / 2))
    sup = r.direcoes["x"].superior
    assert sup is not None and sup.M <= M + 1e-6           # o maior negativo é o do meio (x = 0)
    assert r.direcoes["x"].as_sup >= As * (1 - 1e-3)
    assert any("armadura superior" in a for a in r.avisos)


def test_cortante_com_c_ate_o_pilar_seguinte(r6):
    """P1 +x: só as estacas antes de P2 contam: c = 0 − (−1,6) = 1,6 m (E2), não 3,6 m; S2 a d/2 da face."""
    c = next(c for c in r6.cortantes if c.pilar == "P1" and c.lado == "+x")
    assert c.c == pytest.approx(1.6)
    assert c.motivo == "d/2 da face"
    assert c.posicao == pytest.approx(-1.6 + 0.84 / 2)


def _b_puncao(estacas, N=2000.0, My=0.0):
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in enumerate(estacas, 1))
    return (Bloco("BP", ((-2.0, -2.0), (2.0, -2.0), (2.0, 2.0), (-2.0, 2.0)), 0.60, est,
                  (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),), fck=25.0),
            Carregamento("c", {"P1": Esforcos(N=N, My=My)}, com_peso_proprio=False))


def test_puncao_do_pilar_a_mao():
    """Bloco 4 × 4 × 0,60, d = 0,60 − 0,06 = 0,54, estacas nos cantos (±1,6): fora do C′ (canto do pilar a 1,98 m
    do eixo da estaca > 2d + r = 1,28). N = 2000, My = 300 (C1 = C2 = 0,40)."""
    b, c = _b_puncao([(-1.6, -1.6), (1.6, -1.6), (1.6, 1.6), (-1.6, 1.6)], My=300.0)
    r = fl.calcular(b, c)
    d = 0.54
    pc = {p.contorno: p for p in r.puncao if p.elemento == "P1"}
    assert pc["C"].tau == pytest.approx(2000 / (1.6 * d), rel=1e-9)
    u1 = 1.6 + 2 * math.pi * 2 * d
    Wp = 0.4 ** 2 / 2 + 0.4 * 0.4 + 4 * 0.4 * d + 16 * d * d + 2 * math.pi * d * 0.4
    assert pc["C′"].desconto == 0.0
    assert pc["C′"].u == pytest.approx(u1, rel=1e-3)          # arcos por cordas (16 por quarto)
    assert pc["C′"].tau == pytest.approx(2000 / (u1 * d) + 0.60 * 300 / (Wp * d), rel=2e-3)


def test_estaca_cortada_ao_meio_pelo_c1():
    """Estacas em cruz com o eixo sobre o trecho reto do C′ (0,20 + 2d = 1,28 do centro): metade de cada uma fica
    dentro; o desconto é metade da soma das reações = N/2 (sem peso próprio)."""
    t = 0.20 + 2 * 0.54
    b, c = _b_puncao([(t, 0.0), (0.0, t), (-t, 0.0), (0.0, -t)])
    r = fl.calcular(b, c)
    c1 = next(p for p in r.puncao if p.elemento == "P1" and p.contorno == "C′")
    soma = sum(v[2] for v in r.solido.reacoes.values())
    assert soma == pytest.approx(2000.0, rel=1e-6)
    assert c1.desconto == pytest.approx(soma / 2, rel=1e-6)
    assert c1.FSd == pytest.approx(1000.0, rel=1e-6)


def test_cortante_na_face_ceb():
    """Bloco 1,9 × 1,9 × 0,80, 4 estacas ø40 em ±0,6, pilar 40 × 40, N = 2000, peso próprio: R = (N + W)/4.
    +x: face 0,20, borda da estaca a 0,40 < 0,20 + d/2 → S2 na face; d = 0,74; b2 = 0,40 + 0,74 = 1,14;
    d1 = 0,6 − 0,2 = 0,4 → h2 = mín(0,74; 0,60) = 0,60; c = 0,40; total do corte = 2R − W(x > 0,2)."""
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in
                enumerate([(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)], 1))
    b = Bloco("B4", ((-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95)), 0.80, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),), fck=25.0)
    N = 2000.0
    r = fl.calcular(b, Carregamento("c", {"P1": Esforcos(N=N)}))
    W = 25.0 * 1.9 * 1.9 * 0.8
    R = (N + W) / 4
    c = next(c for c in r.cortantes if c.lado == "+x")
    assert c.motivo == "estaca a menos de d/2 da face" and c.posicao == pytest.approx(0.20)
    assert (c.b2, c.h2, c.c) == pytest.approx((1.14, 0.60, 0.40))
    assert c.V_total == pytest.approx(2 * R - 25.0 * 1.9 * 0.8 * 0.75, rel=1e-6)
    assert 0 < c.V <= c.V_total + 1e-6
    assert c.Tm == pytest.approx(1000 * 0.25 / 1.5 * (1 - 0.40 / (5 * 0.74)) * 1.14 * 0.60 * 5.0, rel=1e-9)
