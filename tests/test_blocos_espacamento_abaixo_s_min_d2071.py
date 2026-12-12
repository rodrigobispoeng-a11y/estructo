"""D-2071 (OBRA-7, B2, 11/12/2026): malha que não cabe com o espaçamento mínimo de 10 cm desce até a folga livre
mínima (NBR 6118:2023, 18.3.2.2, com os 2,5 cm do escritório), como o TQS (BLOCO.LST do B2: «52 ø25 c/7,5»).
Antes: «malha de 207,9 cm² não cabe em 382 cm».

Oráculo à mão (modelo do escritório n = ⌊trecho/s⌋ + 1, áreas da NBR 7480):
- até s = 10: ø25 c/10 → 39 barras · 4,909 = 191,4 cm² < 207,9 (não cabe, como antes);
- s = 9 (limite do ø25 = 2,5 + máx(2,5; 2,5) = 5 cm): ø10..ø20 c/9 não chegam (ø20: 43 · 3,142 = 135,1); ø25 c/9 → 43
  barras · 4,909 = 211,1 cm² ≥ 207,9 → ø25 c/9.
"""
import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.reacoes import ForaDoDominio


def test_b2_desce_o_espacamento_ate_caber():
    par = ar.Parametros()
    assert ar._malha(207.9, 382, par, 10.0, 25) == (25.0, 9, 43)


def test_limites_por_bitola():
    par = ar.Parametros()
    assert [ar.espacamento_limite(phi, par) for phi in (10.0, 16.0, 20.0, 25.0)] == [4, 5, 5, 5]


def test_o_que_cabia_ate_s_min_nao_muda():
    # 150 cm²: ø20 c/10 → 39 · 3,142 = 122,5 (não); ø25 c/13 → 30 · 4,909 = 147,3 (não); ø25 c/12 → 32 · 4,909 = 157,1
    assert ar._malha(150.0, 382, ar.Parametros(), 10.0, 25) == (25.0, 12, 32)


def test_nem_no_limite_recusa():
    # ø25 c/5 → 77 barras · 4,909 = 378 cm² < 400
    with pytest.raises(ForaDoDominio):
        ar._malha(400.0, 382, ar.Parametros(), 10.0, 25)
