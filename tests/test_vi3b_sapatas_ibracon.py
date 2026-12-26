"""VI.3b — sapatas, camada C3 do plano de validação independente: o motor de sapata isolada
(`estructo.fundacoes.sapatas`: `contato`, `flexao`, `puncao`) contra os exemplos resolvidos do IBRACON, fonte A ao lado
do Bastos (classe C) e do CEB-70 já usados nos testes do SapataCalc.

Fonte (cópia de trabalho na pasta privada do projeto, nunca no repositório):
- [IB2] IBRACON/ABECE, *Estruturas de concreto armado*, v. 2, 1ª ed., São Paulo: IBRACON, 2022, cap. B14 (fundações),
  escrito pela NBR 6118:2014 (nos itens usados aqui, 17.2.2, 19.5.2 e 22.6, a 2023 com a Emenda 1:2026 tem as mesmas
  fórmulas):
  - 14.3.2.4.1 (p. 336 a 339): sapata 1,05 × 1,05 sob pilar 20 × 20 (23 × 23 com o cobrimento), Nd = 315 kN, C30;
  - 14.3.2.4.2 (p. 340 a 344): sapata 2,50 × 2,50 sob pilar 30 × 30, Nd = 600 kN, Md = 100 kN·m, C25;
  - 14.3.2.5 (p. 344 a 349): sapata 2,20 × 2,00 sob pilar 60 × 40, Nd = 1040 kN, Myd = 280, Mxd = 190 kN·m, C20.

O método de flexão é o mesmo do motor (seção S1 a 0,15 do lado do pilar para dentro da face, CEB-70) e o bloco
retangular é o mesmo (x = 1,25·d·(1 − √(1 − Md/(0,425·b·d²·fcd)))). Diferenças de modelo, que o teste não esconde:
- o livro não desconta o peso da sapata nem a reação do solo sob o pilar (FSd = Nd no contorno C); o motor desconta
  (19.5.2.1), com τSd menor;
- no ex. 14.3.2.5 o livro lê as tensões num ábaco (Montoya) com contato parcial e calcula os momentos com uma tensão
  média; o motor resolve o contato exato. Aqui confere-se o contato exato pelo equilíbrio e a armadura pela fórmula.

Divergências do livro (D-665, classificadas antes das asserções): volumes arredondados (ex. 1); σmáx = 135,17 kPa com
e = 0,17 m arredondado, enquanto o próprio texto usa 134,4 kPa adiante, e o momento 201,88 kN·m sai do 135,17 (com o
valor exato, 201,04); τRd2 = 4435 kPa com αv2 = 0,92 num C25 (é 0,90: 4339 kPa); tensões do ábaco no ex. 3 que não
fecham o equilíbrio (Σ = 1121 kN contra 1040 kN); o 3º termo de τSd do ex. 3.

Tolerâncias fixadas antes de rodar: pressões 0,05 kPa contra a conta à mão (o livro com 2 casas); momentos 0,1 kN·m;
armaduras 0,02 cm²; x impresso com 3 casas a 0,001 m (o livro ora arredonda, ora trunca); volumes 1e-4 m³; tensões de punção 1 kPa contra a conta à mão.
Unidades do motor: kN, m, kPa; armaduras em m².
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.fundacoes.sapatas import contato as ct
from estructo.fundacoes.sapatas import flexao as fx
from estructo.fundacoes.sapatas import puncao as pu

C20, C25, C30 = fx.Materiais(20, 500), fx.Materiais(25, 500), fx.Materiais(30, 500)


# ------------------------------------------------------------------------------------- 14.3.2.4.1: força centrada


def _sapata_1():
    """Base 1,05 × 1,05, h = 0,40, h0 = 0,15, plataforma 0,33 × 0,33 (fig. 14.14)."""
    return fx.Forma(1.05, 1.05, 0.40, 0.15, (-0.165, 0.165, -0.165, 0.165))


def test_ex1_area_altura_e_volume():
    """[IB2] 14.3.2.4.1: Ntotal = 1,05·300 = 315 kN; A = 315/285 = 1,105 m², a = √A = 1,05 m;
    h ≥ (105 − 23)/3 = 27,3 cm → 40 cm (rígida, 22.6.1: h ≥ (2/3)·c, c = 41 cm).
    Volume à mão (tronco de pirâmide de bases semelhantes): Vb = 0,15·1,05² = 0,165375 m³;
    Vtr = 0,25/3·(1,1025 + √(1,1025·0,1089) + 0,1089) = 0,129825 m³; o livro arredonda para 0,165 + 0,127."""
    assert 315 / 285 == pytest.approx(1.105, abs=1e-3)
    f = _sapata_1()
    rigida, cx, _cy = fx.classificar(f, (-0.115, 0.115, -0.115, 0.115))
    assert rigida and cx == pytest.approx(0.41)
    vb = 0.15 * 1.05 ** 2
    vtr = 0.25 / 3 * (1.1025 + math.sqrt(1.1025 * 0.1089) + 0.1089)
    assert f.volume == pytest.approx(vb + vtr, abs=1e-4)
    assert 25 * f.volume < 0.05 * 300 / 1.4                  # peso < valor arbitrado (10,71 kN), como no livro


def test_ex1_momento_em_s1_e_armadura():
    """[IB2] 14.3.2.4.1: σ = 315/1,05² = 285,7 kPa (o livro escreve 285); S1 a 0,15·23 cm para dentro da face:
    k = (105 − 23)/2 + 0,15·23 = 44,45 cm; Md = σ·k²/2·1,05 = 285,71·0,4445²/2·1,05 = 29,64 kN·m (livro 29,62).
    Armadura com b = 33 cm, d = 35,5 cm: x = 1,8 cm, As = 1,96 cm² (< 0,15 %·33·40 = 1,98)."""
    f = _sapata_1()
    c = ct.resolver(1.05, 1.05, 315.0, 0.0, 0.0)
    assert c.qmax == pytest.approx(315 / 1.05 ** 2, abs=0.05)
    _v, m = fx.esforcos_no_corte(f, c, 0.0, 0, 0.115 - 0.15 * 0.23, 1)
    assert m == pytest.approx(315 / 1.05 ** 2 * 0.4445 ** 2 / 2 * 1.05, abs=0.1)
    assert m == pytest.approx(29.62, abs=0.1)
    a = fx.armadura_retangular(29.62, 0.33, 0.355, 0.40, C30)
    assert a.x_d * 0.355 == pytest.approx(0.018, abs=5e-4)
    assert a.As * 1e4 == pytest.approx(1.96, abs=0.02)


def test_ex1_compressao_diagonal_no_contorno_c():
    """[IB2] 14.3.2.4.1: τRd2 = 0,27·(1 − 30/250)·30000/1,4 = 5091 kPa (19.5.3.1); o livro faz τSd = 315/(4·0,23·0,355)
    = 964 kPa sem descontar a reação sob o pilar. O motor desconta (19.5.2.1): FSd = 315 − 285,71·0,23² = 299,9 kN,
    τSd = 299,9/(0,92·0,355) = 918 kPa ≤ 964."""
    assert pu.tau_rd2(C30) == pytest.approx(5091, abs=1)
    f = _sapata_1()
    c = ct.resolver(1.05, 1.05, 315.0, 0.0, 0.0)
    r = pu.contorno_c(f, c, 0.0, (-0.115, 0.115, -0.115, 0.115), 315.0, 0.0, 0.0, 0.355, C30)
    f_mao = 315 - 315 / 1.05 ** 2 * 0.23 ** 2
    assert r.F == pytest.approx(f_mao, abs=0.05)
    assert r.u == pytest.approx(0.92)
    assert r.tau_sd == pytest.approx(f_mao / (0.92 * 0.355), abs=1)
    assert r.tau_sd < 315 / (0.92 * 0.355) == pytest.approx(964, abs=1)
    assert r.atende


# ------------------------------------------------------------------------------- 14.3.2.4.2: força e um momento


def test_ex2_tensoes_no_solo():
    """[IB2] 14.3.2.4.2: e = 100/600 = 0,1667 m < a/6 = 0,4167 m (base toda comprimida);
    σ = 600/6,25 ± 6·600·0,1667/2,5³ = 96 ± 38,4 → 134,4 e 57,6 kPa. O livro usa e = 0,17 e imprime 135,17 e 56,83,
    mas adiante (p. 343) usa σmáx = 134,4 kPa, o valor exato (D-665)."""
    c = ct.resolver(2.5, 2.5, 600.0, 100 / 600, 0.0)
    assert c.fracao == pytest.approx(1.0)
    assert c.qmax == pytest.approx(96 + 38.4, abs=0.05)
    assert c.qmin == pytest.approx(96 - 38.4, abs=0.05)
    assert 600 / 2.5 ** 2 + 6 * 600 * 0.17 / 2.5 ** 3 == pytest.approx(135.17, abs=0.01)


def test_ex2_momento_na_secao_s():
    """[IB2] 14.3.2.4.2 (p. 343): S a 0,105 m do centro (0,15 − 0,15·0,30), k = 1,145 m;
    σs = 96 + 100·12·0,105/(2,5·2,5³) = 99,22 kPa; Ms = 2,5·[σs·k²/2 + (σmáx − σs)·k²/3]. Com σmáx = 134,4 (exato):
    201,04 kN·m; o livro usa 135,17 e imprime 201,88 kN·m (D-665)."""
    c = ct.resolver(2.5, 2.5, 600.0, 100 / 600, 0.0)
    f = fx.Forma(2.5, 2.5, 0.75, 0.20, (-0.175, 0.175, -0.175, 0.175))
    _v, m = fx.esforcos_no_corte(f, c, 0.0, 0, 0.105, 1)
    sigma_s = 96 + 100 * 12 * 0.105 / (2.5 * 2.5 ** 3)
    assert sigma_s == pytest.approx(99.22, abs=0.01)
    k = 1.145
    assert m == pytest.approx(2.5 * (sigma_s * k ** 2 / 2 + (134.4 - sigma_s) * k ** 2 / 3), abs=0.1)
    assert 2.5 * (99.22 * k ** 2 / 2 + (135.17 - 99.22) * k ** 2 / 3) == pytest.approx(201.88, abs=0.01)


def test_ex2_armadura():
    """[IB2] 14.3.2.4.2 (p. 344): b = 0,30 m, d = 0,68 m, Md = 201,88 kN·m, C25: x = 0,086 m, As = 7,19 cm²."""
    a = fx.armadura_retangular(201.88, 0.30, 0.68, 0.75, C25)
    assert a.x_d * 0.68 == pytest.approx(0.086, abs=5e-4)
    assert a.As * 1e4 == pytest.approx(7.19, abs=0.02)


def test_ex2_compressao_diagonal_com_momento():
    """[IB2] 14.3.2.4.2 (p. 342): K = 0,60 (C1/C2 = 1), Wp = 0,3²/2 + 0,3·0,3 = 0,135 m², u = 1,2 m, d = 0,695 m;
    τSd = 600/(1,2·0,695) + 0,6·100/(0,135·0,695) = 719,4 + 639,5 = 1358,9 kPa no livro (FSd = Nd). O motor desconta a
    reação sob o pilar: FSd = 600 − 96·0,09 = 591,36 kN, τSd = 709,1 + 639,5 = 1348,6 kPa.
    τRd2 = 0,27·0,90·25000/1,4 = 4339 kPa; o livro usa αv2 = 0,92 (é o do C20) e imprime 4435 (D-665)."""
    caixa = (-0.15, 0.15, -0.15, 0.15)
    u, wpx, wpy = pu.perimetro(pu.caixa_em_poligono(caixa), (0.0, 0.0), 2.5, 2.5)
    assert (u, wpx, wpy) == pytest.approx((1.2, 0.135, 0.135))
    assert pu.coef_k(1.0) == pytest.approx(0.60)
    c = ct.resolver(2.5, 2.5, 600.0, 100 / 600, 0.0)
    f = fx.Forma(2.5, 2.5, 0.75, 0.20, (-0.175, 0.175, -0.175, 0.175))
    r = pu.contorno_c(f, c, 0.0, caixa, 600.0, 0.0, 100.0, 0.695, C25)
    f_mao = 600 - 96 * 0.09
    assert r.F == pytest.approx(f_mao, abs=0.05)
    assert r.tau_sd == pytest.approx(f_mao / (1.2 * 0.695) + 0.6 * 100 / (0.135 * 0.695), abs=1)
    assert 600 / (1.2 * 0.695) + 0.6 * 100 / (0.135 * 0.695) == pytest.approx(1358.9, abs=1)
    assert pu.tau_rd2(C25) == pytest.approx(0.27 * 0.90 * 25000 / 1.4, abs=1)
    assert 0.27 * 0.92 * 25000 / 1.4 == pytest.approx(4435, abs=1)


# ------------------------------------------------------------------------------- 14.3.2.5: força e dois momentos


def _integral_plano(cantos, base_x, base_y, n=800):
    """N, ex, ey do plano de tensões pelos 4 cantos ((+,+), (+,−), (−,+), (−,−)), cortado em zero: conta à mão por
    pontos médios, independente do motor."""
    q11, q1m, qm1, qmm = cantos
    a = (q11 + q1m + qm1 + qmm) / 4
    b = (q11 + q1m - qm1 - qmm) / 4 / (base_x / 2)
    c = (q11 - q1m + qm1 - qmm) / 4 / (base_y / 2)
    xs = ((np.arange(n) + 0.5) / n - 0.5) * base_x
    ys = ((np.arange(n) + 0.5) / n - 0.5) * base_y
    x, y = np.meshgrid(xs, ys)
    q = np.maximum(a + b * x + c * y, 0.0)
    da = base_x * base_y / n ** 2
    n_tot = float(q.sum() * da)
    return n_tot, float((q * x).sum() * da / n_tot), float((q * y).sum() * da / n_tot)


def test_ex3_contato_parcial_exato_e_abaco_do_livro():
    """[IB2] 14.3.2.5: ex = 280/1040 = 0,27 m, ey = 190/1040 = 0,183 m; ηx + ηy = 0,213 > 1/6: há tração (contato
    parcial). O livro lê no ábaco de Montoya σmáx = 537 kPa (< σRd = 550) e as quinas 340, 195 e −53,7 (virtual).
    Oráculo: equilíbrio. As pressões do motor fecham N, ex e ey pela integração independente (0,1 %); as do ábaco dão
    Σ = 1121 kN e ey = 0,145 m (D-665), e σmáx do motor fica a 1 % do 537 do livro."""
    c = ct.resolver(2.2, 2.0, 1040.0, 280 / 1040, 190 / 1040)
    assert c.fracao < 1.0
    cantos = tuple(float(c.pressao(x, y)) for x, y in ((1.1, 1.0), (1.1, -1.0), (-1.1, 1.0), (-1.1, -1.0)))
    cantos_planos = cantos[:3] + (cantos[1] + cantos[2] - cantos[0],)      # 4ª quina pelo plano (virtual)
    n_tot, ex, ey = _integral_plano(cantos_planos, 2.2, 2.0)
    assert n_tot == pytest.approx(1040, rel=1e-3)
    assert ex == pytest.approx(280 / 1040, rel=1e-3)
    assert ey == pytest.approx(190 / 1040, rel=1e-3)
    assert c.qmax == pytest.approx(537, rel=0.01)
    assert c.qmax < 550
    n_livro, _ex_l, ey_l = _integral_plano((537, 340, 195, -53.7), 2.2, 2.0)
    assert n_livro > 1.05 * 1040 and ey_l < 0.16


def test_ex3_puncao_wp_k_e_trd2():
    """[IB2] 14.3.2.5 (p. 347): pilar 60 × 40, C1 = 0,60, C2 = 0,40: Wpx = 0,6²/2 + 0,6·0,4 = 0,42 m²,
    Wpy = 0,4²/2 + 0,4·0,6 = 0,32 m²; K = 0,65 (C1/C2 = 1,5) e 0,50 (0,667; o livro lê 0,498); u = 2,0 m;
    τRd2 = 0,27·0,92·20000/1,4 = 3548 kPa."""
    u, wpx, wpy = pu.perimetro(pu.caixa_em_poligono((-0.3, 0.3, -0.2, 0.2)), (0.0, 0.0), 2.2, 2.0)
    assert (u, wpx, wpy) == pytest.approx((2.0, 0.42, 0.32))
    assert pu.coef_k(1.5) == pytest.approx(0.65)
    assert pu.coef_k(0.4 / 0.6) == pytest.approx(0.498, abs=0.005)
    assert pu.tau_rd2(C20) == pytest.approx(3548, abs=1)
    assert 1040 / (2.0 * 0.59) == pytest.approx(881, abs=1)                  # 1º termo do livro
    assert 0.65 * 280 / (0.42 * 0.59) == pytest.approx(734, abs=1)           # 2º termo do livro


@pytest.mark.parametrize(("md", "b", "x_livro", "as_livro"), [
    (252.7, 0.40, 0.12, 10.72),       # direção x, seção EE
    (228.0, 0.60, 0.069, 9.32),       # direção y, seção DD
])
def test_ex3_armaduras(md, b, x_livro, as_livro):
    """[IB2] 14.3.2.5 (p. 348 e 349): d = 0,65 − 0,015 − 0,01 − 0,045 = 0,59 m, C20; Md = 252,7 kN·m com b = 0,40
    (x = 0,12 m, As = 10,72 cm²) e Md = 228 kN·m com b = 0,60 (x = 0,069 m, As = 9,32 cm²). O livro imprime x com
    3 casas, ora arredondando (0,11999 → 0,12), ora truncando (0,0696 → 0,069; x/d = 0,117): x fica a menos de uma
    unidade da última casa impressa (0,001 m)."""
    a = fx.armadura_retangular(md, b, 0.59, 0.65, C20)
    assert abs(a.x_d * 0.59 - x_livro) < 0.001
    assert a.As * 1e4 == pytest.approx(as_livro, abs=0.02)
    assert a.ok
