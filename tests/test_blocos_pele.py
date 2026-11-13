"""Armadura de pele do bloco, ARAÚJO (2012), Engenharia Estudo e Pesquisa v. 12 n. 2 p. 28-38, seção 7.
Oráculo: conta à mão abaixo; os exemplos 1 e 2 do artigo (seção 8) entram só como conferência, com a tolerância do
arredondamento que o próprio artigo usa (He com 2 casas, ho/He com 2 casas)."""
import math

import pytest

from estructo.fundacoes.blocos import pele

FYD = 500 / 1.15 * 1000


def test_exemplo1_sem_risco():
    """A = B = 1,60, H = 0,70, Mc = 380. L = √(4·2,56/π) = 1,8054; He = 1,8054·0,7/(1,365·1,8054 + 0,73·0,7) =
    1,26378/(2,46437 + 0,511) = 0,42474; ΔT = 38,96·0,42474 − 5,564·0,42474² = 16,5479 − 1,00377 = 15,544 °C;
    ΔTcr = 20 − 0,8495 = 19,151 → sem risco, 2 cm²/m. (Artigo: 1,81 m; 0,42 m; 15,4 °C; 19,2 °C.)"""
    r = pele.calcular(1.6 * 1.6, 0.7, 25, 380, FYD)
    assert r.L == pytest.approx(1.80541, rel=1e-4) and r.He == pytest.approx(0.42474, rel=1e-4)
    assert r.dT == pytest.approx(15.544, abs=2e-3) and r.dT_cr == pytest.approx(19.151, abs=1e-3)
    assert not r.risco and r.as_face == pytest.approx(2e-4)
    assert r.L == pytest.approx(1.81, abs=0.01) and r.He == pytest.approx(0.42, abs=0.01)


def test_exemplo2_com_risco():
    """A = B = 4,00, H = 1,60, Mc = 380, fck 25, φ 10 mm, c = 0,05 m (o artigo escreve c = 10 cm mas calcula com 5,0 cm),
    wk = 0,2 mm.
    L = √(64/π) = 4,51352; He = 4,51352·1,6/(1,365·4,51352 + 0,73·1,6) = 7,22163/(6,16095 + 1,168) = 0,985356;
    ΔT = 38,96·0,985356 − 5,564·0,970926 = 38,3895 − 5,40223 = 32,987 °C; ΔTcr = 18,029 → risco.
    ho/He = 0,5 − 0,197071 = 0,302929 → ho = 0,298493 m; tr = 1 − 0,5·ln(0,985356) = 1,007376 dia;
    fctm28 = 1,4·2,5^(2/3) = 2,57882 MPa; βcc(tr) = exp(0,25·(1 − √(28/1,007376))) = exp(0,25·(1 − 5,27209)) = 0,343689;
    fctm(tr) = 886,31 kPa; Nr = 0,298493·886,31 = 264,56 kN/m; As,min = 264,56/434 782,6 = 6,0849 cm²/m;
    ρse = 10·0,5·32,987e-5/(3,6·0,2) = 0,0022907; he = min(2,5·(0,05 + 0,005), 0,2985) = 0,1375 m;
    As = 0,0022907·0,1375 = 3,1497 cm²/m < As,min → As,face = 6,0849 cm²/m.
    (Artigo: He 0,99; ΔT 33,1; ΔTcr 18,0; ho 0,30; Nr 264; As,min 6,07; ρ 0,23 %; he 13,75 cm; As 3,16; adota 6,07.)"""
    r = pele.calcular(16.0, 1.6, 25, 380, FYD, phi_mm=10, cobrimento=0.05, wk_mm=0.2)
    assert r.He == pytest.approx(0.985356, rel=1e-5) and r.dT == pytest.approx(32.987, abs=2e-3)
    assert r.risco and r.dT_cr == pytest.approx(18.0293, abs=1e-3)
    assert r.ho == pytest.approx(0.298493, rel=1e-4) and r.tr == pytest.approx(1.007376, rel=1e-5)
    assert r.fctm_tr == pytest.approx(886.31, rel=1e-4) and r.Nr == pytest.approx(264.56, rel=1e-4)
    assert r.as_min * 1e4 == pytest.approx(6.0849, rel=1e-4) and r.rho == pytest.approx(0.0022907, rel=1e-4)
    assert r.he == pytest.approx(0.1375) and r.as_fissuras * 1e4 == pytest.approx(3.1497, rel=1e-4)
    assert r.as_face == r.as_min
    # conferência com os valores arredondados do artigo
    assert r.dT == pytest.approx(33.1, abs=0.2) and r.Nr == pytest.approx(264, abs=1) and r.as_min * 1e4 == pytest.approx(6.07, abs=0.03)


def test_limites_e_avisos():
    """Bloco espesso (A = 10 × 10, H = 3,0): He = 11,284·3/(1,365·11,284 + 2,19) ≈ 1,9 ≥ 1,5 → aviso de validade;
    ho/He = 0,5 − 0,38 = 0,12 → limitado a 0,20; tr = 1 − 0,5·ln(1,9) = 0,68 ≥ 0,5. Mc = 450 fora da faixa → aviso."""
    r = pele.calcular(100.0, 3.0, 30, 450, FYD)
    L = math.sqrt(400 / math.pi)
    He = L * 3 / (1.365 * L + 0.73 * 3)
    assert r.He == pytest.approx(He) and He > 1.5
    assert any("1,5 m" in a for a in r.avisos) and any("300–400" in a for a in r.avisos)
    assert r.risco and r.ho == pytest.approx(0.20 * He)
    with pytest.raises(ValueError):
        pele.calcular(0, 1, 25, 350, FYD)
