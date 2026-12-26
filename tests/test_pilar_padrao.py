"""U.6a e U.6b — pilar-padrão com curvatura aproximada e com κ aproximado (15.8.3.3.2 e 15.8.3.3.3).

Oráculos: norma aplicada à mão com as contas por extenso (D-235); o κ direto é a raiz da equação do 2º grau
calculada à mão, e o iterativo tem de convergir para ela (ROADMAP U.6b).
"""
import math

import pytest

from estructo.pilares.pilar_padrao import (ForaDoDominio, curvatura_aproximada, kappa_aproximado_direto,
                                           kappa_aproximado_iterativo)

FCD = 30_000 / 1.4                  # 21 428,57 kPa
I20 = 0.2 / math.sqrt(12)           # raio de giração da direção de h = 0,20
BASE = dict(nd=1000.0, h=0.20, ac=0.10, fcd=FCD, le=2.80, lam=2.80 / I20, m1d_a=25.0, alfa_b=1.0)


def test_curvatura_aproximada_por_extenso():
    """ν = 1000/(0,10·21 428,57) = 0,46667; 1/r = 0,005/(0,20·0,96667) = 0,025862 > 0,005/0,20 = 0,025 → 0,025;
    M2 = 1000·2,80²/10·0,025 = 19,6; Md,tot = 1,0·25 + 19,6 = 44,6 kN·m."""
    r = curvatura_aproximada(**BASE)
    assert r.nu == pytest.approx(0.466667, rel=1e-5)
    assert r.curvatura == pytest.approx(0.025)
    assert r.m2 == pytest.approx(19.6)
    assert r.md_tot == pytest.approx(44.6)


def test_curvatura_aproximada_sem_limite_e_minimo():
    """Nd = 2000: ν = 0,93333; 1/r = 0,005/(0,2·1,43333) = 0,017442 (abaixo do limite 0,025);
    M2 = 2000·7,84/10·0,017442 = 27,349; αb = 0,4, M1d,A = 60: Md,tot = 24 + 27,349 = 51,349 < 60 → 60."""
    r = curvatura_aproximada(**{**BASE, "nd": 2000.0, "m1d_a": 60.0, "alfa_b": 0.4})
    assert r.curvatura == pytest.approx(0.005 / (0.2 * (2000 / (0.10 * FCD) + 0.5)), rel=1e-9)
    assert r.curvatura == pytest.approx(0.017442, rel=1e-4)
    assert r.m2 == pytest.approx(27.349, rel=1e-4)
    assert r.md_tot == pytest.approx(60.0)


def test_kappa_direto_por_extenso():
    """a = 5·0,2 = 1,0; b = 0,04·1000 − 1000·7,84/320 − 5·0,2·25 = 40 − 24,5 − 25 = −9,5;
    c = −1000·0,04·25 = −1000; M = (9,5 + √(90,25 + 4000))/2 = (9,5 + 63,9551)/2 = 36,7275 kN·m.
    κ = 32·(1 + 5·36,7275/(0,2·1000))·0,46667 = 32·1,91819·0,46667 = 28,645."""
    r = kappa_aproximado_direto(**BASE)
    assert r.md_tot == pytest.approx(36.7275, rel=1e-5)
    assert r.kappa == pytest.approx(28.645, rel=1e-4)


def test_kappa_iterativo_converge_para_o_direto():
    """λ = 48,497; Md = 25/(1 − λ²·ν/(120·κ)) com κ = 32·(1 + 5Md/(0,2·1000))·ν: o ponto fixo é a raiz do direto."""
    it = kappa_aproximado_iterativo(**{k: v for k, v in BASE.items() if k != "le"})
    assert it.md_tot == pytest.approx(36.7275, rel=1e-5)
    assert 2 <= it.iteracoes < 60
    # o ponto fixo satisfaz as duas equações da norma: κ = 32·(1 + 5M/(h·Nd))·ν e M = αb·M1d,A/(1 − λ²ν/(120κ))
    kappa = 32 * (1 + 5 * it.md_tot / (0.2 * 1000)) * it.nu
    assert it.kappa == pytest.approx(kappa)
    assert it.md_tot == pytest.approx(25 / (1 - BASE["lam"] ** 2 * it.nu / (120 * kappa)), rel=1e-10)
    # com outros dados o direto e o iterativo coincidem
    for nd, m1, ab in ((600.0, 12.0, 0.6), (1800.0, 50.0, 0.85)):
        kw = {**BASE, "nd": nd, "m1d_a": m1, "alfa_b": ab}
        d = kappa_aproximado_direto(**kw)
        i = kappa_aproximado_iterativo(**{k: v for k, v in kw.items() if k != "le"})
        assert i.md_tot == pytest.approx(d.md_tot, rel=1e-8)


def test_recusas_com_a_razao():
    with pytest.raises(ForaDoDominio, match="λ"):
        curvatura_aproximada(**{**BASE, "lam": 95.0})
    with pytest.raises(ForaDoDominio, match="simétrica"):
        curvatura_aproximada(**BASE, armadura_simetrica=False)
    with pytest.raises(ForaDoDominio, match="retangular"):
        kappa_aproximado_direto(**BASE, retangular=False)
    with pytest.raises(ForaDoDominio, match="variável"):
        kappa_aproximado_iterativo(**{k: v for k, v in BASE.items() if k != "le"}, secao_constante=False)


@pytest.mark.parametrize("le", [3.8, 4.0, 4.6, 5.0])
def test_kappa_iterativo_robusto_para_lambda_alto(le):
    """Casos da revisão em que a iteração simples oscila ou acusa instabilidade falsa: 20 × 50, Nd = 800 kN,
    M1d,A = M1d,mín = 800·(0,015 + 0,006) = 16,8, αb = 0,4 (λ de 65,8 a 86,6). O ponto fixo tem de ser a raiz
    do direto; para ℓe = 3,8, à mão: b = 0,04·800 − 800·14,44/320 − 5·0,2·6,72 = 32 − 36,1 − 6,72 = −10,82;
    c = −800·0,04·6,72 = −215,04; M = (10,82 + √(117,07 + 4·215,04))/2 = (10,82 + 31,2607)/2 = 21,04 kN·m."""
    kw = dict(nd=800.0, h=0.20, ac=0.10, fcd=FCD, le=le, lam=le / I20, m1d_a=16.8, alfa_b=0.4)
    d = kappa_aproximado_direto(**kw)
    i = kappa_aproximado_iterativo(**{k: v for k, v in kw.items() if k != "le"})
    assert i.md_tot == pytest.approx(d.md_tot, rel=1e-9)
    if le == 3.8:
        assert d.md_tot == pytest.approx(21.04, rel=1e-3)


def test_recusas_de_tracao_e_lambda_incoerente():
    with pytest.raises(ForaDoDominio, match="compressão"):
        curvatura_aproximada(**{**BASE, "nd": -10.0})
    with pytest.raises(ValueError, match="√12"):
        kappa_aproximado_direto(**{**BASE, "lam": 40.0})
    # sem momento de 1ª ordem: nada a majorar (a raiz positiva do 2º grau seria espúria)
    assert kappa_aproximado_direto(**{**BASE, "m1d_a": 0.0}).md_tot == 0.0
