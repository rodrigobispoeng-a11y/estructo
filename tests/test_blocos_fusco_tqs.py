"""Q.5j3: Fusco A e B na leitura do TQS (padrão desde 29/11/2026; D-703).

Oráculo: cálculo à mão, passo a passo, com as fórmulas da página do TQS (docs.tqs.com.br, id 3870, transcritas da
imagem na rodada de 29/11/2026), escritas em cada teste. Conferência (não oráculo; baseline do TQS ainda a conferir
pelo Eng. Rodrigo): listagem do CT-B3-h80 no TQS V26 — x = 19,92 (A) e 22,26 cm (B), z = 62,8 e 61,7 cm,
Rs(B) = 808,6 kN, ângulos 52,9° e 52,4°, área ampliada do A 6109,8 cm² com 41,2 > 35,7 kgf/cm² (ERRO). O TQS usa
fyk = 5000 kgf/cm² (fyd = 42,64 kN/cm²), daí As 18,63 e 18,96 contra 18,25 e 18,61 aqui (fyd = 43,48).

Bloco CT-B3: 2 estacas Ø 40 a ±0,60 m em x, bloco 2,00 × 0,80, h = 0,80, pilar 50 × 30 (x × y), fck 25, fyk 500,
Nd = 2100 kN (1050 por estaca), seção do pilar retangular (ap = 0,50), d' = 0,072 (d = 0,728, o do TQS: 80 − 1 − 6,2).
"""
import math

import pytest

from estructo.fundacoes.blocos import fusco as fu
from estructo.fundacoes.blocos.comparacao import armadura_fusco
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

FYD = 500.0 / 1.15 / 10.0          # kN/cm²
FCD = 25.0 / 1.4 * 1000.0          # kPa


def _ctb3(h=0.80):
    est = (Estaca("E1", -0.6, 0.0, 0.40), Estaca("E2", 0.6, 0.0, 0.40))
    cont = ((-1.0, -0.4), (1.0, -0.4), (1.0, 0.4), (-1.0, 0.4))
    return Bloco("B", cont, h, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.50, 0.30)),), fck=25.0, fyk=500.0)


def _carga(N, **m):
    return Carregamento("ELU", {"P1": Esforcos(N=N, **m)}, com_peso_proprio=False)


def _x_a(tg):
    # α = 0,5/0,3 = 1,6667; ρ·fyd/(0,2·fcd) = 0,03 × 434,78/3,5714 = 3,6522; dentro = 1/1,2 − 3,6522 − 4,25 = −7,0689
    # raiz = √(1 + 4 × 1,6667 × 1,2 × 7,0689/2,6667²) = √(1 + 7,9525) = 2,9921
    # x = 0,30 × 2,6667/(4·tg) × (2,9921 − 1) = 0,39841/tg
    al = 0.5 / 0.3
    dentro = 1 / 1.2 - 0.03 * 434.7826 / (0.2 * 17.857143) - 4.25
    return 0.30 * (1 + al) / (4 * tg) * (-1 + math.sqrt(1 - 4 * al * 1.2 * dentro / (1 + al) ** 2))


def test_x_do_fusco_a_pela_formula_do_tqs():
    assert _x_a(1.0) == pytest.approx(0.39841, abs=1e-5)             # θ1 = 45°
    assert _x_a(2.0) == pytest.approx(0.19921, abs=1e-5)             # limite arctg 2: o x da listagem (19,92)
    assert fu.x_tqs_a(0.5, 0.3, 0.03, 25.0, 500.0, 2.0) == pytest.approx(_x_a(2.0), rel=1e-6)
    assert fu.x_tqs_a(0.3, 0.5, 0.03, 25.0, 500.0, 1.0) == pytest.approx(_x_a(1.0), rel=1e-6)   # a ≥ b


def test_x_do_fusco_b_pela_formula_do_tqs():
    # (0,5 + 2x)(0,3 + 2x) = 1,2 × 2100/3571,43 = 0,70560 → 4x² + 1,6x − 0,55560 = 0 → x = 0,22297 m (TQS 22,26)
    x = (-1.6 + math.sqrt(1.6 ** 2 + 16 * (1.2 * 2100 / (0.2 * FCD) - 0.15))) / 8
    assert x == pytest.approx(0.22297, abs=1e-5)
    assert fu.x_tqs_b(0.5, 0.3, 2100.0, 25.0) == pytest.approx(x, rel=1e-9)


def test_ct_b3_fusco_a_e_b():
    a, b = armadura_fusco(_ctb3(), _carga(2100.0), secao="retangular", d_linha=0.072)
    # A: x = 0,19921; z = 0,728 − 0,09960 = 0,62840; c = 0,60 − 0,25 × 0,50 = 0,475; Rs = 1050 × 0,475/0,62840 = 793,7 kN
    za = 0.728 - _x_a(2.0) / 2
    assert a.as_x == pytest.approx(1050 * 0.475 / za / FYD, rel=1e-6)
    assert round(a.as_x, 2) == 18.25
    # B: z = 0,728 − 0,11148 = 0,61652; Rs = 808,98 kN (TQS 808,6); As = 18,61
    zb = 0.728 - 0.222966 / 2
    assert b.as_x == pytest.approx(1050 * 0.475 / zb / FYD, rel=1e-5)
    assert round(b.as_x, 2) == 18.61
    # ângulos arctg(z/c): 52,9° e 52,4° (como na listagem)
    assert any(n == "θ = 52,9°" for n in a.notas) and any(n == "θ = 52,4°" for n in b.notas)
    # A: área ampliada min(0,5 + 0,3984; 0,85 × 2,0) × min(0,3 + 0,3984; 0,85 × 0,8) = 0,8984 × 0,68 = 0,61091 m²
    #    1,2 × 2100/0,61091 = 4124,9 kPa > 3571,4 → razão 1,15, NÃO ATENDE (o TQS acusa 41,2 > 35,7)
    assert any(n.startswith("plano x: σ/limite = 1,15") and "NÃO ATENDE" in n for n in a.notas)
    # B: min(0,5 + 0,4459; 1,7) × min(0,3 + 0,4459; 0,68) = 0,9459 × 0,68 → 3917,6 kPa → 1,10
    assert any(n.startswith("plano x: σ/limite = 1,10") for n in b.notas)
    # estaca: 1050/(π·0,2²) = 8355,6 kPa contra 0,9 × 18/1,4 = 11 571 kPa → 0,72
    assert any(n.startswith("estaca: σ/limite = 0,72") for n in a.notas)
    assert not any(n.startswith("pilar:") for n in a.notas)


def test_limite_x_meia_altura_e_angulo():
    # bloco h = 0,30: 0,5·h = 0,15 < 0,19921 → x = 0,15 no A; d = 0,23, z = 0,155; θ = arctg(0,155/0,475) = 18,1°
    a, _ = armadura_fusco(_ctb3(h=0.30), _carga(2100.0), secao="retangular", d_linha=0.07)
    assert a.as_x == pytest.approx(1050 * 0.475 / (0.23 - 0.075) / FYD, rel=1e-6)
    assert any("θ = 18,1°" in n and "NÃO ATENDE" in n for n in a.notas)


def test_leitura_invalida():
    with pytest.raises(ValueError):
        armadura_fusco(_ctb3(), _carga(2100.0), leitura="outra")
