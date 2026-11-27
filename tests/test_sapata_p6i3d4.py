"""P.6i3d4: punção da sapata de um pilar (contornos C e C′, pilar de borda).

Oráculos à mão (NBR 6118:2023, 19.5.2.1 a 19.5.2.4, 19.5.3.1, 19.5.3.2, Tabela 19.2): pilar 40 × 40, C25, h = 0,50,
cobrimento 5 cm, Ø 10: d médio = 0,50 − 0,05 − 0,01 = 0,44. Os cantos do contorno a 2d são arcos aproximados por
cordas (16 por quarto de volta, como no SapataCalc); a tolerância 2·10⁻³ cobre a corda (sen(π/64)/(π/64) = 0,9996).
"""
import math

import pytest

from estructo.fundacoes.sapatas import contato as ct
from estructo.fundacoes.sapatas import flexao as fx
from estructo.fundacoes.sapatas import puncao as pc

MAT = fx.Materiais(25.0, 500.0)
CENTRO = (-0.2, 0.2, -0.2, 0.2)
FCD = 25 / 1.4 * 1000
D = 0.44


def _reta(B, h=0.5):
    return fx.Forma(B, B, h, h, (-B / 2, B / 2, -B / 2, B / 2))


def test_coef_k():
    """Tabela 19.2: 0,45 até C1/C2 = 0,5; 0,60 em 1; 0,70 em 2; 0,80 a partir de 3; linear entre os pontos."""
    assert [pc.coef_k(r) for r in (0.4, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0)] == pytest.approx(
        [0.45, 0.45, 0.60, 0.65, 0.70, 0.80, 0.80])


def test_contorno_c_com_momento():
    """B = 2, peso 70 (q − g = 250 kPa sob o pilar mesmo com o momento, pois a parte linear se anula na seção
    simétrica): FSd = 1000 − 250·0,16 = 960; u = 1,6; τSd = 960/(1,6·0,44) + 0,6·50/(Wp·0,44), Wp do retângulo
    = C1²/2 + C1·C2 = 0,24; τRd2 = 0,27·(1 − 25/250)·fcd."""
    c = ct.resolver(2.0, 2.0, 1070.0, 50.0 / 1070.0, 0.0)
    r = pc.contorno_c(_reta(2.0), c, 70.0, CENTRO, 1000.0, 0.0, 50.0, D, MAT)
    assert (r.u, r.F) == pytest.approx((1.6, 960.0))
    assert r.tau_sd == pytest.approx(960 / (1.6 * D) + 0.6 * 50 / (0.24 * D))
    assert r.tau_rd == pytest.approx(0.27 * 0.9 * FCD) and r.atende


def test_contorno_c1_interno():
    """B = 3, sem peso, N = 1000 centrado: q = 1000/9. C′ a 2d = 0,88: u = 1,6 + 2π·0,88; área 0,16 + 4·0,4·0,88 +
    π·0,88²; FSd = 1000 − área·1000/9. Com My = 100: Wp1 = C1²/2 + C1·C2 + 4·C2·d + 16·d² + 2π·d·C1 (19.5.2.2, d = 0,44)
    = 5,14744; termo 0,6·100/(Wp1·d). τRd1 = 0,13·(1 + √(20/44))·(100·0,005·25)^(1/3) com ρ = 0,5 %."""
    c = ct.resolver(3.0, 3.0, 1000.0, 0.0, 0.0)
    r = pc.contorno_c1(_reta(3.0), c, 0.0, CENTRO, 1000.0, 0.0, 100.0, D, 0.005, MAT)
    u = 1.6 + 2 * math.pi * 0.88
    area = 0.16 + 4 * 0.4 * 0.88 + math.pi * 0.88 ** 2
    F = 1000 - area * 1000 / 9
    wp = 0.08 + 0.16 + 4 * 0.4 * D + 16 * D * D + 2 * math.pi * D * 0.4
    assert r.modelo == "interno" and r.u == pytest.approx(u, rel=2e-3) and r.F == pytest.approx(F, rel=2e-3)
    assert r.tau_sd == pytest.approx(F / (u * D) + 0.6 * 100 / (wp * D), rel=2e-3)
    assert r.tau_rd == pytest.approx(0.13 * (1 + math.sqrt(20 / 44)) * (100 * 0.005 * 25) ** (1 / 3) * 1000)


def test_pilar_de_borda():
    """Divisa: pilar x ∈ [−1,5; −1,1] na borda x = −B/2 de B = 3. C: u = 3·0,4 (a face na borda não conta).
    C′ (r = 0,88): u = 2·0,4 (retas em y = ±1,08) + 2 quartos de círculo + 0,4 (frente) = 0,8 + π·0,88 + 0,4.
    u*: trechos perpendiculares à borda limitados a mín(1,5d; 0,5·C1) = 0,20 da face interna (x ≥ −1,3):
    u* = 0,4 + π·0,88 + 0,4. Centroide de u*: retas −1,2·0,4 = −0,48; arcos 2·0,88·(−1,1·π/2 + 0,88) = −1,49226;
    frente −0,22·0,4 = −0,088; x̄ = −2,06026/u*; e* = |x̄ + 1,3| = 0,72202. Área de C′ na base: 0,16 + 0,88·0,4 +
    2·0,4·0,88 + π·0,88²/2; FSd = 1000 − área·1000/9; sem momentos τSd = FSd/(u*·d)."""
    caixa = (-1.5, -1.1, -0.2, 0.2)
    c = ct.resolver(3.0, 3.0, 1000.0, 0.0, 0.0)
    rc = pc.contorno_c(_reta(3.0), c, 0.0, caixa, 1000.0, 0.0, 0.0, D, MAT)
    assert rc.u == pytest.approx(1.2)
    r = pc.contorno_c1(_reta(3.0), c, 0.0, caixa, 1000.0, 0.0, 0.0, D, 0.005, MAT)
    ured = 0.8 + math.pi * 0.88
    xb = (-0.48 + 2 * 0.88 * (-1.1 * math.pi / 2 + 0.88) - 0.088) / ured
    area = 0.16 + 0.88 * 0.4 + 2 * 0.4 * 0.88 + math.pi * 0.88 ** 2 / 2
    F = 1000 - area * 1000 / 9
    assert r.modelo == "borda"
    assert r.u == pytest.approx(1.2 + math.pi * 0.88, rel=2e-3) and r.u_red == pytest.approx(ured, rel=2e-3)
    assert r.e_estrela == pytest.approx(abs(xb + 1.3), rel=2e-3) and abs(xb + 1.3) == pytest.approx(0.72202, abs=1e-5)
    assert r.F == pytest.approx(F, rel=2e-3) and r.tau_sd == pytest.approx(F / (ured * D), rel=3e-3)


def test_c1_cortado_sem_tocar_e_rigida():
    """Pilar x ∈ [0,6; 1,0] em B = 3: C′ (r = 0,88) passa da borda x = 1,5 e a face não toca: só o trecho dentro da
    sapata ("recortado"). u = 0,4 (lado esquerdo) + 2·0,4 (retas em y = ±1,08) + 2 quartos à esquerda (π·0,88) + os
    dois arcos da direita só onde x ≤ 1,5: θ de acos(0,5/0,88) a π/2, 0,88·(π/2 − acos(0,5/0,88)) cada.
    Na rígida não há C′ (22.6.2.2)."""
    caixa = (0.6, 1.0, -0.2, 0.2)
    c = ct.resolver(3.0, 3.0, 1000.0, 0.0, 0.0)
    r = pc.contorno_c1(_reta(3.0), c, 0.0, caixa, 1000.0, 0.0, 0.0, D, 0.005, MAT)
    u = 0.4 + 0.8 + math.pi * 0.88 + 2 * 0.88 * (math.pi / 2 - math.acos(0.5 / 0.88))
    assert r.modelo == "recortado" and r.u == pytest.approx(u, rel=3e-3)
    res = pc.verificar(_reta(2.0, 0.6), CENTRO, ct.resolver(2.0, 2.0, 1000.0, 0.0, 0.0), 0.0, 1000.0, 0.0, 0.0, MAT,
                       0.05, 10.0, 0.005, rigida=True)
    assert res.c1 is None and res.c.d == pytest.approx(0.54)


def test_d_no_contorno_da_chanfrada():
    """Chanfrada 2 × 2, h1 = 0,60, h0 = 0,25, plataforma ±0,25: a 0,30 da face (x = 0,50) a espessura é
    0,25 + 0,35·(1 − 0,5)/(1 − 0,25) = 0,48333 e d = 0,48333 − 0,06 = 0,42333; na face, d = 0,54."""
    forma = fx.Forma(2.0, 2.0, 0.6, 0.25, (-0.25, 0.25, -0.25, 0.25))
    assert pc._d_contorno(forma, CENTRO, 0.0, 0.05, 10.0) == pytest.approx(0.54)
    assert pc._d_contorno(forma, CENTRO, 0.3, 0.05, 10.0) == pytest.approx(0.25 + 0.35 * 0.5 / 0.75 - 0.06)


def _borda_oraculo():
    ured = 0.8 + math.pi * 0.88
    area = 0.16 + 0.88 * 0.4 + 2 * 0.4 * 0.88 + math.pi * 0.88 ** 2 / 2
    F = 1000 - area * 1000 / 9
    e = abs((-0.48 + 2 * 0.88 * (-1.1 * math.pi / 2 + 0.88) - 0.088) / ured + 1.3)
    wpx = 2 * 0.04 + 2 * 0.88 * (0.2 * math.pi / 2 + 0.88) + 1.08 * 0.4      # ∫|x + 1,3| dℓ
    wpy = 2 * 1.08 * 0.4 + 2 * 0.88 * (0.2 * math.pi / 2 + 0.88) + 0.04      # ∫|y| dℓ
    return ured, F, e, wpx, wpy


@pytest.mark.parametrize("My", [300.0, 800.0])
def test_pilar_de_borda_com_momentos(My):
    """O pilar de borda acima com Mx = 80 (paralelo à borda) e My (perpendicular). 19.5.2.3: MSd1 = My − FSd·e* ≥ 0,
    K1 = K(C1/C2 = 1) = 0,6, K2 = K(C2/(2·C1) = 0,5) = 0,45, Wp no perímetro u inteiro:
    Wpx = ∫|x + 1,3| dℓ = 2·0,04 (retas) + 2·0,88·(0,2·π/2 + 0,88) (arcos) + 1,08·0,4 (frente) = 2,61372;
    Wpy = ∫|y| dℓ = 2·1,08·0,4 + 2·0,88·(0,2·π/2 + 0,88) + 0,04 = 3,00572.
    Com My = 300, FSd·e* = 526,9 > 300 e MSd1 = 0; com My = 800, MSd1 = 800 − 526,9."""
    caixa = (-1.5, -1.1, -0.2, 0.2)
    c = ct.resolver(3.0, 3.0, 1000.0, 0.0, 0.0)
    r = pc.contorno_c1(_reta(3.0), c, 0.0, caixa, 1000.0, 80.0, My, D, 0.005, MAT)
    ured, F, e, wpx, wpy = _borda_oraculo()
    assert wpx == pytest.approx(2.61372, abs=1e-5) and wpy == pytest.approx(3.00572, abs=1e-5)
    t = F / (ured * D) + 0.6 * max(My - F * e, 0.0) / (wpx * D) + 0.45 * 80 / (wpy * D)
    assert r.modelo == "borda" and r.tau_sd == pytest.approx(t, rel=3e-3)


def test_pilar_de_canto_e_bordas_opostas():
    """Canto: caixa (−1,5; −1,1; −1,5; −1,1) em B = 3. C′: um quarto de círculo (π·0,88/2) e duas retas de 0,4:
    u = 2,1823; u* com as retas limitadas a 0,20 da face interna: 1,7823; e* = |(−0,24 − 0,044 + 0,88·(−1,1·π/2 +
    0,88))/u* + 1,3| = 0,72202 nas duas bordas. Área na base 0,16 + 2·0,4·0,88 + π·0,88²/4; sem momentos
    τSd = FSd/(u*·d). Pilar encostado nas bordas opostas (B = 0,40): não verificado."""
    caixa = (-1.5, -1.1, -1.5, -1.1)
    c = ct.resolver(3.0, 3.0, 1000.0, 0.0, 0.0)
    r = pc.contorno_c1(_reta(3.0), c, 0.0, caixa, 1000.0, 0.0, 0.0, D, 0.005, MAT)
    ured = 0.4 + math.pi * 0.88 / 2
    e = abs((-0.24 - 0.044 + 0.88 * (-1.1 * math.pi / 2 + 0.88)) / ured + 1.3)
    F = 1000 - (0.16 + 2 * 0.4 * 0.88 + math.pi * 0.88 ** 2 / 4) * 1000 / 9
    assert r.modelo == "canto" and r.u == pytest.approx(0.8 + math.pi * 0.88 / 2, rel=2e-3)
    assert r.u_red == pytest.approx(ured, rel=2e-3) and r.e_estrela == pytest.approx(e, rel=2e-3)
    assert r.tau_sd == pytest.approx(F / (ured * D), rel=3e-3)
    forma = fx.Forma(0.4, 3.0, 0.5, 0.5, (-0.2, 0.2, -1.5, 1.5))
    r = pc.contorno_c1(forma, ct.resolver(0.4, 3.0, 1000.0, 0.0, 0.0), 0.0, CENTRO, 1000.0, 0.0, 0.0, D, 0.005, MAT)
    assert r.atende is None and "opostas" in r.motivo


def test_reacao_na_chanfrada_desconta_o_peso():
    """Na base inteira a reação líquida é N − P (o contato equilibra N, o peso P sai pela espessura)."""
    forma = fx.Forma(2.0, 2.0, 0.6, 0.25, (-0.25, 0.25, -0.25, 0.25))
    c = ct.resolver(2.0, 2.0, 1100.0, 0.0, 0.0)
    base = pc.caixa_em_poligono((-1.0, 1.0, -1.0, 1.0))
    assert pc.reacao_no_poligono(forma, c, 100.0, base) == pytest.approx(1000.0, rel=1e-4)
