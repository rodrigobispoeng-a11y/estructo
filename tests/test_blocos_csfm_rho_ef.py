"""Q.5h5 — ρef automático pela Fig. 3.3 do CSFM (Kaufmann et al. 2020, seção 3.3.4, eq. 3.4; o livro fica em
privado/LIVROS, aqui só os números).

Oráculo: as faixas da viga-parede de Schlaich feitas à mão no Q.5h2 (cabeçalho de test_blocos_csfm_schlaich.py),
refeitas abaixo com a regra do cobrimento da Fig. 3.3b (D-713): Øc,eff = Ø·√(540/2,599) = 14,414·Ø; espessura 0,4 m,
2 barras por linha.

#7 (Ø 22,2 mm, 774 mm² por linha), Øc,eff/2 = 0,160 m, z = 0,04 / 0,19 / 0,32 / 0,46:
- z = 0,04: abaixo, a face a 0,04 (< 0,160); acima, meio do caminho até 0,19 = 0,075; a face corta, então o lado de
  cima fica com o cobrimento: 0,04 → faixa 0,08 m, ρef = 774/(80·400) = 2,419 % (o Q.5h2 usou 0,115 m e 1,683 %,
  sem a condição do cobrimento);
- z = 0,19: 0,075 + 0,065 = 0,140 m → 1,382 %; z = 0,32: 0,065 + 0,070 = 0,135 m → 1,433 %;
- z = 0,46: 0,070 + 0,160 = 0,230 m → 0,841 % (iguais ao Q.5h2).
#5 horizontais (Ø 15,9 mm, 398 mm²), z de 2,06 a 2,54 a cada 0,08 (um grupo, passo iv): 0,48 + 2·0,1145 = 0,709 m
para 7 linhas, ρef = 7·398/(709·400) = 0,982 % (o Q.5h2 anotou 0,982 % para as horizontais).
Verticais na seção horizontal acima da abertura (x de −0,25 a 7,25): #4 (Ø 12,7 mm, 258 mm²) em 0,40 / 0,70 / 1,01 /
1,30 / 1,61 e #5 de 1,80 a 2,29:
- #4 em 1,61: 0,0915 para cada lado (vizinhas a 0,31 e 0,19) → 0,183 m; largura min(0,4; 2·0,183) = 0,366 m;
  ρef = 258/(183·366) = 0,385 % (o Q.5h2 deu «até 0,385 % com a faixa reduzida»);
- #5: a primeira (1,80) fica a 0,19 da #4 de 1,61 → 0,095 para baixo; a última, 0,1145 para cima; grupo de 7:
  0,49 + 0,095 + 0,1145 = 0,6995 m, ρef = 7·398/(699,5·400) = 0,996 % (o Q.5h2 deu 0,968 % sem a vizinha #4).
"""
from __future__ import annotations

import pytest

from estructo.fundacoes.blocos import csfm as cs

FT, FCT = 540.0, 0.3 * 25.5 ** (2 / 3)


def test_phi_c_ef_eq_3_4():
    assert FCT == pytest.approx(2.599, abs=1e-3)
    assert cs.phi_c_ef(0.0222, FT, FCT) == pytest.approx(0.320, abs=1e-3)
    assert cs.phi_c_ef(0.0159, FT, FCT) == pytest.approx(0.229, abs=1e-3)
    assert cs.phi_c_ef(0.0127, FT, FCT) == pytest.approx(0.183, abs=1e-3)


def test_faixas_horizontais_da_viga_de_schlaich():
    cotas = [0.04, 0.19, 0.32, 0.46] + [2.06 + 0.08 * k for k in range(7)]
    phis = [0.0222] * 4 + [0.0159] * 7
    areas = [774e-6] * 4 + [398e-6] * 7
    rho = cs.rho_ef_linhas(cotas, phis, areas, (0.0, 4.7), FT, FCT, 0.4, n_largura=[2] * 11)
    assert rho[:4] == pytest.approx([0.02419, 0.01382, 0.01433, 0.00841], rel=2e-3)
    assert rho[4:] == pytest.approx([0.00982] * 7, rel=2e-3)


def test_faixas_verticais_da_viga_de_schlaich():
    xs4 = [0.40, 0.70, 1.01, 1.30, 1.61]
    xs5 = [1.80, 1.88, 1.96, 2.05, 2.12, 2.20, 2.29]
    rho = cs.rho_ef_linhas(xs4 + xs5, [0.0127] * 5 + [0.0159] * 7, [258e-6] * 5 + [398e-6] * 7, (-0.25, 7.25),
                           FT, FCT, 0.4, n_largura=[2] * 12)
    assert rho[4] == pytest.approx(0.00385, rel=3e-3)
    assert rho[5:] == pytest.approx([0.00996] * 7, rel=2e-3)


def test_grupo_com_bitolas_diferentes_tem_o_mesmo_phi_sobre_rho():
    """Passo iv: duas linhas a 0,05 m (um grupo) com Ø 20 (314 mm²) e Ø 10 (78,5 mm²), largura 1 m, longe das faces:
    altura total = 0,05 + Øc,eff(20)/2 + Øc,eff(10)/2 (à mão: 14,414·(0,01 + 0,005) = 0,2162 → 0,2662 m); a área se
    reparte na razão As/Ø (314/20 : 78,5/10 = 15,7 : 7,85 = 2 : 1), então Ø/ρef é o mesmo nas duas."""
    rho = cs.rho_ef_linhas([1.0, 1.05], [0.020, 0.010], [314e-6, 78.5e-6], (0.0, 3.0), FT, FCT, 1.0)
    a_tot = 0.05 + 14.414 * 0.015
    assert a_tot == pytest.approx(0.2662, abs=1e-4)
    assert rho[0] == pytest.approx(314e-6 / (a_tot * 2 / 3), rel=1e-3)
    assert 0.020 / rho[0] == pytest.approx(0.010 / rho[1], rel=1e-9)


def test_linha_unica_junto_a_face_e_a_regra_do_bloco():
    """Uma linha a d' da face, longe da outra: faixa min(Øc,eff; 2·d') (a regra do csfm_bloco desde o Q.5h3)."""
    for d in (0.05, 0.10, 0.30):
        r = cs.rho_ef_linhas([d], [0.020], [10e-4], (0.0, 1.5), 540.0, 2.56, 0.5)[0]
        faixa = min(0.020 * (540 / 2.56) ** 0.5, 2 * d)
        assert r == pytest.approx(10e-4 / (0.5 * faixa), rel=1e-9)
