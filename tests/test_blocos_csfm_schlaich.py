"""Q.5h2 — viga-parede de Schlaich resolvida pelo CSFM (Kaufmann, Mata-Falcón, Weber, Galkovski, Tran, Kabelac,
Konstantinovic, Gehri, Thoma: «Compatible Stress Field Method», 2020, seção 5.2, Figs. 5.1 e 5.3, Tabela 5.1).

Oráculo: carga última do livro com aderência perfeita (modelo 4) = 3 626 kN. O livro resolve a viga com o programa
dele (IDEA StatiCa Detail); a geometria das barras foi lida das figuras (notas na pasta do projeto, fora do
repositório: blocos-csfm/Q5H2-NOTAS.md), por isso a tolerância é de 5 %, não a de 1 % dos casos analíticos de test_blocos_csfm.py.

Enrijecimento à tração (TCM, padrão do livro): ρef de cada linha de barras pela Fig. 3.3, feito à mão abaixo
(`RHO_EF`). Øc,eff = Ø·√(ft/fct) (eq. 3.4), ft = ftk = 540 MPa, fct = 0,3·25,5^(2/3) = 2,599 MPa:
√(540/2,599) = 14,414; Øc,eff = 0,183 m (#4), 0,229 m (#5), 0,320 m (#7); #5 e #7 passam de 0,4/2: a faixa ativada
pega a espessura toda (0,4 m) e a altura da faixa sai da simetria com as linhas vizinhas (Fig. 3.3b):
- #7 (2 × 387 = 774 mm² por linha), linhas a mais de 100 mm umas das outras (sem redistribuição, Fig. 3.3 passo iv):
  z = 0,04: da face (0) ao meio até 0,19 (0,115) → 0,115 m, ρef = 774/(115·400) = 1,683 %;
  z = 0,19: 0,115 a 0,255 → 0,140 m, 1,382 %; z = 0,32: 0,255 a 0,39 → 0,135 m, 1,433 %;
  z = 0,46: 0,39 a 0,46 + 0,160 → 0,230 m, 0,841 %. As diagonais levam a taxa da linha em que terminam.
- #5 (2 × 199 = 398 mm²), 7 linhas a ~80 mm (mesmo grupo, ρef igual, passo iv): faixa total 0,49 + 0,229 = 0,719 m,
  0,1027 m por linha, ρef = 398/(102,7·400) = 0,968 % (conta das verticais, x de 1,80 a 2,29; usada também nas
  horizontais, z de 2,06 a 2,54, que dariam 0,982 %).
- #4 (258 mm²) a 0,30 m: faixa 0,183 m (Øc,eff < 0,4/2: na espessura seria ainda menor), ρef ≥ 0,352 %, e até
  0,385 % com a faixa reduzida, < ρcr = 0,625 % (eq. 3.5): barra nua (D-708 c, sem POM).

A carga entra por deslocamento imposto da placa de carga (controle por deslocamento, 3.6.7 do livro): com o
controle de carga o Newton secante deixava de equilibrar antes do colapso na malha de 0,10 m (2 300 kN)."""
from __future__ import annotations

import math
import sys

import numpy as np
import pytest

from estructo.fundacoes.blocos import csfm as cs

CARGA_LIVRO = 3626.0  # kN, seção 5.2, modelo 4

# Bitolas americanas da Fig. 5.3 (#4, #5, #7), em m² e m; duas faces por linha.
AREA = {4: 129e-6, 5: 199e-6, 7: 387e-6}
DIAM = {4: 0.0127, 5: 0.0159, 7: 0.0222}


# ρef por (bitola, cota z da linha) — ver o cabeçalho; None = barra nua
RHO_EF = {(7, 0.04): 0.01683, (7, 0.19): 0.01382, (7, 0.32): 0.01433, (7, 0.46): 0.00841, 5: 0.00968, 4: None}


def _grade(chaves, h):
    """Malha com nós nas bordas das placas e da abertura (chaves) e passo ≤ h."""
    out = [chaves[0]]
    for a, b in zip(chaves[:-1], chaves[1:]):
        n = max(1, math.ceil((b - a) / h - 1e-9))
        out += list(a + (b - a) * np.arange(1, n + 1) / n)
    return np.array(out)


def _viga_schlaich(h: float):
    c = cs.Concreto(25.5, gama_c=1.5, alfa_cc=1.0)            # Tabela 5.1
    aco = cs.Aco(fyk=500, ftk=540, eps_uk=0.05, gama_s=1.15)  # Tabela 5.1
    xs = _grade([-0.25, 0.25, 1.75, 4.15, 4.85, 6.75, 7.25], h)
    ys = np.r_[-0.1, _grade([0.0, 0.5, 2.0, 4.7], h), 4.8]
    m = cs.Modelo(xs, ys, 0.4, c, aco)
    xm, ym = (xs[:-1] + xs[1:]) / 2, (ys[:-1] + ys[1:]) / 2
    for i, x in enumerate(xm):
        for j, y in enumerate(ym):
            if y < 0:                                         # placas dos apoios (0,50 m)
                m.ativo[i, j] = (-0.25 < x < 0.25) or (6.75 < x < 7.25)
                m.material[i, j] = 1
            elif y > 4.7:                                     # placa da carga (0,70 m em x = 4,50)
                m.ativo[i, j] = 4.15 < x < 4.85
                m.material[i, j] = 1
            elif 0.25 < x < 1.75 and 0.5 < y < 2.0:           # abertura
                m.ativo[i, j] = False

    def barra(p0, p1, n, z=None):
        rho = RHO_EF[(n, z)] if n == 7 else RHO_EF[n]
        m.barras.append(cs.Barra(p0, p1, 2 * AREA[n], DIAM[n], rho))

    for x in (0.40, 0.70, 1.01, 1.30, 1.61):
        barra((x, 2.05), (x, 4.65), 4)
    for x in (1.80, 1.88, 1.96, 2.05, 2.12, 2.20, 2.29):
        barra((x, 0.04), (x, 4.65), 5)
    for z in (2.54, 2.46, 2.38, 2.30, 2.22, 2.14, 2.06):
        barra((-0.2, z), (4.25, z), 5)
    for z in (1.86, 1.56, 1.26, 0.96, 0.65):
        barra((1.80, z), (4.25, z), 4)
    barra((-0.2, 0.46), (7.2, 0.46), 7, 0.46)
    barra((-0.2, 0.04), (7.2, 0.04), 7, 0.04)
    for z0, zb in ((4.17, 0.32), (3.97, 0.19)):              # diagonais a 45° que viram tirante
        xb = -0.2 + (z0 - zb)
        barra((-0.2, z0), (xb, zb), 7, zb)
        barra((xb, zb), (7.2, zb), 7, zb)
    for n in m.nos_na_reta(-0.25, -0.1, 0.25, -0.1) + m.nos_na_reta(6.75, -0.1, 7.25, -0.1):
        m.fixos[2 * n + 1] = 0.0
    m.fixos[2 * m.no_mais_proximo(0.0, -0.1)] = 0.0
    desl = {2 * n + 1: -0.0005 for n in m.nos_na_reta(4.15, 4.8, 4.85, 4.8)}
    return m, desl


def _carga_ultima(h: float):
    m, desl = _viga_schlaich(h)
    return cs.calcular(m, passos=40, fator_max=40.0, precisao=0.005, tol=2e-3, max_iter=80, deslocamento=desl)


def test_schlaich_malha_020():
    r = _carga_ultima(0.2)
    assert r.curva[-1][1] < 0.95 * r.reacao_max                       # passou do pico (ramo descendente)
    assert r.reacao_max == pytest.approx(CARGA_LIVRO, rel=0.05)


@pytest.mark.lento
def test_schlaich_malha_010():
    r = _carga_ultima(0.1)
    assert r.curva[-1][1] < 0.95 * r.reacao_max                       # passou do pico (ramo descendente)
    assert r.reacao_max == pytest.approx(CARGA_LIVRO, rel=0.05)


def _rho_ef_automatico() -> dict:
    """Q.5h5: a mesma tabela RHO_EF, agora pelo ρef automático da Fig. 3.3 (`cs.rho_ef_linhas`, D-713; à mão em
    test_blocos_csfm_rho_ef.py). #4 continua abaixo de ρcr (barra nua)."""
    ft, fct = 540.0, cs.Concreto(25.5, gama_c=1.5, alfa_cc=1.0).fct
    z7 = [0.04, 0.19, 0.32, 0.46]
    h5 = [2.06 + 0.08 * k for k in range(7)]
    rh = cs.rho_ef_linhas(z7 + h5, [DIAM[7]] * 4 + [DIAM[5]] * 7, [2 * AREA[7]] * 4 + [2 * AREA[5]] * 7,
                          (0.0, 4.7), ft, fct, 0.4, n_largura=[2] * 11)
    xs4, xs5 = [0.40, 0.70, 1.01, 1.30, 1.61], [1.80, 1.88, 1.96, 2.05, 2.12, 2.20, 2.29]
    rv = cs.rho_ef_linhas(xs4 + xs5, [DIAM[4]] * 5 + [DIAM[5]] * 7, [2 * AREA[4]] * 5 + [2 * AREA[5]] * 7,
                          (-0.25, 7.25), ft, fct, 0.4, n_largura=[2] * 12)
    out = {(7, z): r for z, r in zip(z7, rh[:4])}
    out[5] = min(rh[4], rv[5])                          # uma taxa para as #5 (como no Q.5h2): a menor
    out[4] = None
    return out


@pytest.mark.parametrize("h", [0.2, pytest.param(0.1, marks=pytest.mark.lento)])
def test_schlaich_com_rho_ef_automatico(h, monkeypatch):
    """O oráculo do livro (3 626 kN, a 5 %) continua com o ρef automático no lugar do feito à mão."""
    auto = _rho_ef_automatico()
    assert auto[(7, 0.04)] == pytest.approx(0.02419, rel=3e-3)
    monkeypatch.setattr(sys.modules[__name__], "RHO_EF", auto)
    r = _carga_ultima(h)
    assert r.reacao_max == pytest.approx(CARGA_LIVRO, rel=0.05)
