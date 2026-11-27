"""Q.3b2: R2 com a cabeça da estaca engastada no bloco (rigidez à rotação e acoplamento). Oráculos independentes:
elementos finitos de viga sobre molas de Winkler (montados aqui, sem o código do app) e a solução fechada do sistema
2×2 do bloco simétrico, à mão."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.fundacoes.blocos.contrato import (
    Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, cabeca_winkler, retangulo)
from estructo.fundacoes.blocos.reacoes import rigido_6gl

EI, KH = 4.0e4, 1.5e4                     # kN·m² e kN/m² (dados de exemplo)


def _flexibilidade_fe(EI, kh, L=20.0, n=400):
    """Viga de Euler-Bernoulli sobre base de Winkler, elementos de Hermite com a matriz consistente da base
    (kh·l/420·[156, 22l, 54, −13l; …]); ponta livre. Graus (w, w') com ζ para baixo. Devolve a flexibilidade da cabeça
    em (w, φ) com φ = −w' (convenção do contrato: φs > 0 desloca o eixo abaixo da cabeça para −t)."""
    l = L / n
    kb = EI / l ** 3 * np.array([[12, 6 * l, -12, 6 * l], [6 * l, 4 * l * l, -6 * l, 2 * l * l],
                                 [-12, -6 * l, 12, -6 * l], [6 * l, 2 * l * l, -6 * l, 4 * l * l]])
    kf = kh * l / 420 * np.array([[156, 22 * l, 54, -13 * l], [22 * l, 4 * l * l, 13 * l, -3 * l * l],
                                  [54, 13 * l, 156, -22 * l], [-13 * l, -3 * l * l, -22 * l, 4 * l * l]])
    K = np.zeros((2 * n + 2, 2 * n + 2))
    for e in range(n):
        K[2 * e:2 * e + 4, 2 * e:2 * e + 4] += kb + kf
    F = np.zeros((2 * n + 2, 2))
    F[0, 0] = 1.0                                       # H = 1 em +w
    F[1, 1] = -1.0                                      # M = 1 conjugado de φ = −w'
    X = np.linalg.solve(K, F)
    T = np.array([[1.0, 0.0], [0.0, -1.0]])
    return T @ X[:2, :]


def test_cabeca_winkler_contra_elementos_finitos():
    kt, ka, kr = cabeca_winkler(EI, KH)
    flex = np.linalg.inv(np.array([[kt, ka], [ka, kr]]))
    fe = _flexibilidade_fe(EI, KH)
    assert flex == pytest.approx(fe, rel=2e-3)
    b = (KH / (4 * EI)) ** 0.25
    assert 1 / kt == pytest.approx(b / KH)              # cabeça impedida de girar: δ = β·H/kh
    assert flex[0, 0] == pytest.approx(2 * b / KH)      # cabeça livre: δ = 2β·H/kh


def _bloco(k_ax, a=0.6, h=1.0):
    kt, ka, kr = cabeca_winkler(EI, KH)
    est = tuple(Estaca(f"E{i}", x, y, 0.4, rigidez_axial=k_ax, rigidez_transversal=kt, rigidez_acoplada=ka,
                       rigidez_rotacao=kr) for i, (x, y) in enumerate([(-a, -a), (a, -a), (a, a), (-a, a)]))
    return Bloco("B1", ((-1, -1), (1, -1), (1, 1), (-1, 1)), h, est, (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),))


def test_bloco_de_4_estacas_engastadas_com_forca_horizontal():
    # Vx = H no topo (z = h = 1,0; cabeças em z = 0): em O, Fx = H e My = H·h. Graus (ux, θy), 4 estacas iguais:
    #   K_uu = 4·kt, K_uθ = 4·k_acop, K_θθ = 4·k_rot + k·Σx² = 4·k_rot + 4·k·a²   (vertical: s = x̂ × (−ẑ) = ŷ)
    # Cramer: ux = (K_θθ·H − K_uθ·H·h)/det, θy = (K_uu·H·h − K_uθ·H)/det
    # cada estaca: H_i = kt·ux + k_acop·θy, M_i = (k_acop·ux + k_rot·θy) em +y, C_i = k·x_i·θy
    H, a, h, k = 50.0, 0.6, 1.0, 2.0e5
    kt, ka, kr = cabeca_winkler(EI, KH)
    Kuu, Kut, Ktt = 4 * kt, 4 * ka, 4 * kr + 4 * k * a * a
    det = Kuu * Ktt - Kut ** 2
    ux, ty = (Ktt * H - Kut * H * h) / det, (Kuu * H * h - Kut * H) / det
    r = rigido_6gl(_bloco(k), Carregamento("C", {"P1": Esforcos(Vx=H)}, com_peso_proprio=False))
    assert r.deslocamento[0] == pytest.approx(ux) and r.deslocamento[4] == pytest.approx(ty)
    assert not any(r.nao_absorvido_forca) and not any(r.nao_absorvido_momento)
    for e in r.estacas:
        x = {"E0": -a, "E1": a, "E2": a, "E3": -a}[e.id]
        assert e.transversal == pytest.approx((kt * ux + ka * ty, 0.0, 0.0), abs=1e-9)
        assert e.momento == pytest.approx((0.0, ka * ux + kr * ty, 0.0), abs=1e-9)
        assert e.normal == pytest.approx(k * x * ty)
    # equilíbrio de momento em y no plano das cabeças: momentos das cabeças + binário das normais (Σ x_i·C_i) = H·h
    assert 4 * (ka * ux + kr * ty) + 4 * k * a * a * ty == pytest.approx(H * h)


def test_engaste_perfeito_no_limite_de_estacas_rigidas():
    # rigidez axial enorme: o bloco não gira e cada cabeça anda β·(H/4)/kh (Hetényi, cabeça impedida de girar)
    H = 40.0
    r = rigido_6gl(_bloco(1e13), Carregamento("C", {"P1": Esforcos(Vx=H)}, com_peso_proprio=False))
    b = (KH / (4 * EI)) ** 0.25
    assert r.deslocamento[0] == pytest.approx(b * (H / 4) / KH, rel=1e-6)
    assert abs(r.deslocamento[4]) < 1e-9


def test_rigidez_da_cabeca_invalida():
    est = (Estaca("E0", -0.6, 0, 0.4, rigidez_axial=1e5, rigidez_transversal=1e3, rigidez_acoplada=2e3,
                  rigidez_rotacao=1e3), Estaca("E1", 0.6, 0, 0.4, rigidez_axial=1e5))
    b = Bloco("B1", ((-1, -0.4), (1, -0.4), (1, 0.4), (-1, 0.4)), 0.8, est, (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),))
    with pytest.raises(ValueError, match="não é positiva"):
        rigido_6gl(b, Carregamento("C", {"P1": Esforcos(N=100)}, com_peso_proprio=False))
    sem_axial = (Estaca("E0", -0.6, 0, 0.4, rigidez_rotacao=1e3), Estaca("E1", 0.6, 0, 0.4))
    with pytest.raises(ValueError, match="exige rigidez axial"):
        rigido_6gl(Bloco("B1", b.contorno, 0.8, sem_axial, b.pilares),
                   Carregamento("C", {"P1": Esforcos(N=100)}, com_peso_proprio=False))
    assert math.isfinite(cabeca_winkler(EI, KH)[0])


def test_r1_recusa_e_trelica_avisa_o_engaste():
    from estructo.fundacoes.blocos import bielas as bt
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio, nokkentved
    b = _bloco(2.0e5)
    car = Carregamento("C", {"P1": Esforcos(N=1000, Vx=50)}, com_peso_proprio=False)
    with pytest.raises(ForaDoDominio, match="engastada"):
        nokkentved(b, car)
    # Q.5d2b: a treliça passou a levar o momento da cabeça por binário (D-252, `test_blocos_engaste_trelica`); recusa
    # só a estaca inclinada engastada
    assert any("D-252" in a for a in bt.montar(b, car, rigido_6gl(b, car)).avisos)
    neg = Bloco("B1", b.contorno, 1.0, (Estaca("E0", 0, 0, 0.4, rigidez_axial=1e5, rigidez_rotacao=-5.0),), b.pilares)
    with pytest.raises(ValueError, match="≥ 0"):
        rigido_6gl(neg, car)
