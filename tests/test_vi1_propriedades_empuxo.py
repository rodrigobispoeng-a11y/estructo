"""VI.1: perfis do Hypothesis e primeiras propriedades (plano de validação independente, camada C6, seção 5 «Muros»).

Propriedades-piloto, escolhidas para provar a infraestrutura num motor já validado por livro (MuroCalc portado; Das,
*Principles of Foundation Engineering*, 7ª ed., cap. 7). Cada uma vale para toda entrada do domínio, não só para os
exemplos do livro:
1. Ka ≤ K0 ≤ Kp (Rankine e Jaky): ativo, repouso e passivo em ordem. À mão: com s = sen φ',
   Ka = (1 − s)/(1 + s) ≤ 1 − s = K0 porque 1 + s ≥ 1; K0 = 1 − s ≤ (1 + s)/(1 − s) = Kp porque (1 − s)² ≤ 1 + s.
2. Coulomb com δ = β = θ = 0 é igual ao Rankine (Das, cap. 7: Ka = tg²(45° − φ'/2) nos dois).
3. Coulomb com paramento vertical (θ = 0) e δ = β é igual ao Rankine com terrapleno β (Das, cap. 7).
4. Ka de Rankine não cresce com φ' (solo mais resistente, empuxo menor).
5. Solo homogêneo seco sem sobrecarga: E = ½·Ka·γ·H² (Das, cap. 7), logo E(k·H) = k²·E(H).
6. Com sobrecarga q: E = Ka·(½·γ·H² + q·H) (Das, cap. 7).
7. A água não reduz o empuxo horizontal total quando γsat ≥ γ: Ka·(γsat − γw) + γw ≥ Ka·γ porque Ka ≤ 1.
"""
from __future__ import annotations

import math

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from estructo.analitico import empuxo_muro as analitico  # 2ª implementação (ângulos em rad)
from estructo.fundacoes.muros.motor.empuxo import empuxo_ativo, ka_coulomb, ka_rankine
from estructo.fundacoes.muros.motor.estabilidade import kp_rankine

pytestmark = pytest.mark.propriedade

PHI = st.floats(min_value=0.0, max_value=50.0, allow_nan=False)         # φ' de solos reais (Das, tabela de φ')
PHI_POS = st.floats(min_value=15.0, max_value=45.0, allow_nan=False)
GAMMA = st.floats(min_value=14.0, max_value=22.0, allow_nan=False)      # kN/m³
ALTURA = st.floats(min_value=0.5, max_value=12.0, allow_nan=False)      # m
Q = st.floats(min_value=0.0, max_value=50.0, allow_nan=False)           # kPa
# Erro absoluto admitido no Ka do Rankine do motor: √(cos²β − cos²φ') cancela com φ' → 0 (erro ~1e-16 dentro da raiz,
# ~1e-8 fora). Ver test_coulomb_sem_atrito_e_sem_inclinacoes_e_rankine e o diário do VI.1.
TOL_RANKINE = 1e-7


def _rel(a, b, tol=1e-9):
    return math.isclose(a, b, rel_tol=tol, abs_tol=1e-12)


# ---------------------------------------------------------------------------------------------- infraestrutura
def test_perfil_padrao_semente_fixa_e_200_exemplos():
    """Plano, C6: a suíte normal roda ~200 exemplos por propriedade com sorteio reprodutível (derandomize: a entrada
    deriva do próprio teste, igual em toda máquina e rodada) e sem banco de exemplos."""
    import os

    from hypothesis import settings as s
    if os.environ.get("ESTRUCTO_HIPOTESE_PERFIL", "padrao") != "padrao":
        pytest.skip("rodada com outro perfil")
    atual = s.default
    assert atual.max_examples == 200
    assert atual.derandomize is True
    assert atual.database is None
    assert atual.deadline is None
    longa = s.get_profile("longa")
    assert longa.max_examples >= 10_000          # plano, C6: rodada longa de 10 000 a 100 000
    assert longa.deadline is None


def test_mesma_rodada_gera_os_mesmos_exemplos():
    """Determinismo: rodar a mesma propriedade duas vezes sorteia exatamente a mesma sequência de entradas."""
    def uma_rodada() -> list[float]:
        vistos: list[float] = []

        @settings(max_examples=50, derandomize=True, database=None)
        @given(PHI)
        def registra(phi):
            vistos.append(phi)
        registra()
        return vistos

    vistos = [uma_rodada(), uma_rodada()]
    assert vistos[0] == vistos[1] and len(vistos[0]) >= 10


# ---------------------------------------------------------------------------------------------- propriedades
@given(PHI)
def test_ka_k0_kp_em_ordem(phi):
    ka, k0, kp = ka_rankine(phi), analitico.k0_jaky(math.radians(phi)), kp_rankine(phi)
    assert ka <= k0 + TOL_RANKINE
    assert k0 <= kp + 1e-12
    assert 0 < ka <= 1 + 1e-12 and kp >= 1 - 1e-12


@given(PHI)
def test_coulomb_sem_atrito_e_sem_inclinacoes_e_rankine(phi):
    """Tolerância absoluta 1e-7, fixada pela análise do arredondamento antes de comparar: o `ka_rankine` do motor
    calcula √(cos²β − cos²φ'), e com β = 0 e φ' → 0 a subtração cancela (erro absoluto ~1e-16 dentro da raiz, ~1e-8
    fora). Achado da 1ª rodada (VI.1): φ' = 1,2e-7° dá Ka = 1 no Rankine e 1 − 4e-9 no Coulomb e na forma tg²
    (exatos); irrelevante para projeto, registrado no diário do VI.1."""
    exato = math.tan(math.radians(45 - phi / 2)) ** 2
    assert math.isclose(ka_coulomb(phi, 0.0, 0.0, 0.0), exato, rel_tol=1e-12, abs_tol=1e-14)
    assert math.isclose(ka_rankine(phi, 0.0), exato, rel_tol=0.0, abs_tol=TOL_RANKINE)


@given(PHI, st.floats(min_value=0.0, max_value=1.0), st.floats(min_value=-20.0, max_value=30.0))
def test_duas_implementacoes_independentes_do_ka_concordam(phi, fracao, theta):
    """Programação em N versões (plano, C5 item 4): o motor do MuroCalc (graus, com β) e `estructo.analitico.empuxo_muro`
    (rad, β = 0), escritos à parte a partir do Das, dão o mesmo Ka."""
    delta = fracao * phi
    assume(math.cos(math.radians(delta + theta)) > 0.05)
    assert math.isclose(ka_coulomb(phi, delta, 0.0, theta),
                        analitico.ka_coulomb(math.radians(phi), math.radians(delta), math.radians(theta)),
                        rel_tol=1e-12, abs_tol=1e-14)
    assert math.isclose(ka_rankine(phi), analitico.ka_rankine(math.radians(phi)), rel_tol=0.0, abs_tol=TOL_RANKINE)


@given(PHI_POS, st.floats(min_value=0.0, max_value=1.0))
def test_coulomb_vertical_com_delta_igual_a_beta_e_rankine_inclinado(phi, fracao):
    beta = fracao * phi
    # TOL_RANKINE: com β → φ' a raiz do Rankine cancela como com φ' → 0 (achado da rodada longa de 27/11, φ' = 16°)
    assert math.isclose(ka_coulomb(phi, delta=beta, beta=beta, theta=0.0), ka_rankine(phi, beta),
                        rel_tol=0.0, abs_tol=TOL_RANKINE)


@given(PHI, PHI)
def test_ka_nao_cresce_com_phi(phi1, phi2):
    lo, hi = sorted((phi1, phi2))
    assert ka_rankine(hi) <= ka_rankine(lo) * (1 + 1e-12)


@given(GAMMA, PHI_POS, ALTURA, st.floats(min_value=1.1, max_value=3.0))
def test_empuxo_seco_cresce_com_o_quadrado_da_altura(gamma, phi, h, k):
    assume(h * k <= 30.0)
    e1 = empuxo_ativo(gamma, phi, h)["E"]
    e2 = empuxo_ativo(gamma, phi, k * h)["E"]
    assert _rel(e1, 0.5 * ka_rankine(phi) * gamma * h * h, tol=1e-9)
    assert _rel(e2, k * k * e1, tol=1e-9)


@given(GAMMA, PHI_POS, ALTURA, Q)
def test_empuxo_com_sobrecarga(gamma, phi, h, q):
    e = empuxo_ativo(gamma, phi, h, q=q)["E"]
    assert _rel(e, ka_rankine(phi) * (0.5 * gamma * h * h + q * h), tol=1e-9)


@given(GAMMA, st.floats(min_value=0.0, max_value=4.0), PHI_POS, ALTURA, st.floats(min_value=0.0, max_value=1.0))
def test_agua_nao_reduz_o_empuxo_horizontal_total(gamma, acrescimo, phi, h, fracao_na):
    gamma_sat = gamma + acrescimo
    seco = empuxo_ativo(gamma, phi, h)["total"]["Eh"]
    com_agua = empuxo_ativo(gamma, phi, h, nivel_agua=fracao_na * h, gamma_sat=gamma_sat)["total"]["Eh"]
    assert com_agua >= seco * (1 - 1e-12)


@pytest.mark.parametrize("na", [0.0, 1e-13, 1e-12, 2e-12])
def test_na_no_pe_do_plano_e_o_solo_seco(na):
    """D-2750, contraexemplo da rodada longa (γ = 14, φ' = 37°, H = 1 m, NA a 1e-12 m do pé): sem altura de água o empuxo
    é o do solo seco, ½·Ka·γ·H² (Das, cap. 7), com Ka = tg²(45° − 37°/2). O motor perdia a última fatia do diagrama."""
    exato = 0.5 * math.tan(math.radians(45 - 37 / 2)) ** 2 * 14.0
    r = empuxo_ativo(14.0, 37.0, 1.0, nivel_agua=na, gamma_sat=14.0)["total"]["Eh"]
    assert math.isclose(r, exato, rel_tol=1e-13)


def test_na_no_pe_do_plano_nao_exige_gama_saturado():
    """D-2750: NA no pé (dentro da tolerância geométrica de 1e-12 m) não tem solo submerso."""
    assert empuxo_ativo(14.0, 37.0, 1.0, nivel_agua=1e-12)["total"]["Eh"] == empuxo_ativo(14.0, 37.0, 1.0)["total"]["Eh"]
