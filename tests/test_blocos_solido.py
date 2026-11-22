"""Q.3e R5: bloco como sólido 3D elástico (hexaedro de 20 nós), motor do bloco flexível e do campo de tensões.

Oráculos independentes, todos refeitos à mão aqui:
1. Patch test: campo de deslocamento linear imposto no contorno de uma malha irregular → deformação e tensão
   constantes iguais a D·ε em todos os nós (condição de convergência do elemento; Zienkiewicz e Taylor, *The Finite
   Element Method*, v. 1, 6.ª ed., 2005, cap. 9).
2. Viga biapoiada com carga uniforme: σx no meio do vão = M/W com M = qL²/8 e flecha de Timoshenko
   w = 5qL⁴/(384EI) + qL²/(8·κ·G·A), κ = 5/6 (Timoshenko e Gere, *Mechanics of Materials*).
3. Bloco simétrico de 4 estacas com pilar centrado: cada reação = (N + W)/4 por simetria; ΣR = N + W.
4. Bloco sobre molas iguais muito mais flexíveis que ele (k = 2·10⁴ kN/m): reações de Nokkentved (corpo rígido) Ri = P/n + My·xi/Σx² − Mx·yi/Σy².
5. Seção pela face do pilar: o momento e a cortante integrados das tensões são os da estática da parte além do
   corte (reações das estacas e peso próprio dessa parte).
"""
import math

import numpy as np
import pytest

from estructo.fundacoes.blocos import solido as so
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

E, NU = 30e6, 0.2


def _d(E, nu):
    lam = E * nu / ((1 + nu) * (1 - 2 * nu))
    mu = E / (2 * (1 + nu))
    D = np.zeros((6, 6))
    D[:3, :3] = lam
    D[np.arange(3), np.arange(3)] += 2 * mu
    D[3:, 3:] = np.eye(3) * mu
    return D


def test_patch_campo_linear():
    m = so.malha_estruturada([0.0, 0.3, 1.0], [0.0, 0.45, 0.6], [0.0, 0.2, 0.25, 0.5])
    eps = np.array([1e-4, -2e-4, 3e-4, 0.5e-4, -1e-4, 2e-4])     # εx, εy, εz, γxy, γyz, γzx
    def campo(p):
        x, y, z = p
        return np.array([eps[0] * x + eps[3] * y / 2 + eps[5] * z / 2,
                         eps[3] * x / 2 + eps[1] * y + eps[4] * z / 2,
                         eps[5] * x / 2 + eps[4] * y / 2 + eps[2] * z])
    K = so.rigidez_global(m, E, NU)
    borda = np.where(np.isclose(m.nos[:, 0], 0) | np.isclose(m.nos[:, 0], 1) | np.isclose(m.nos[:, 1], 0)
                     | np.isclose(m.nos[:, 1], 0.6) | np.isclose(m.nos[:, 2], 0) | np.isclose(m.nos[:, 2], 0.5))[0]
    u = np.zeros(3 * len(m.nos))
    fix = np.concatenate([3 * borda + c for c in range(3)])
    for n in borda:
        u[3 * n:3 * n + 3] = campo(m.nos[n])
    livre = np.setdiff1d(np.arange(len(u)), fix)
    assert len(livre) > 0
    from scipy.sparse.linalg import spsolve
    u[livre] = spsolve(K[livre][:, livre].tocsc(), -K[livre][:, fix] @ u[fix])
    for n in range(len(m.nos)):
        assert u[3 * n:3 * n + 3] == pytest.approx(campo(m.nos[n]), abs=1e-12)
    sig = so.tensoes_nos(m, u, E, NU)
    assert np.allclose(sig, _d(E, NU) @ eps, rtol=1e-8, atol=1e-6)


def test_viga_biapoiada_timoshenko():
    L, b, h, q = 4.0, 0.3, 0.4, 20.0       # m, kN/m
    xs = np.linspace(0, L, 21)
    m = so.malha_estruturada(xs, [0, b / 2, b], np.linspace(0, h, 5))
    K = so.rigidez_global(m, E, NU)
    F = np.zeros(3 * len(m.nos))
    F += so.forca_superficie(m, "z1", (0.0, 0.0, -q / b))       # pressão no topo, kN/m²
    apoios = [n for n, (x, y, z) in enumerate(m.nos) if np.isclose(z, 0) and (np.isclose(x, 0) or np.isclose(x, L))]
    fix = [3 * n + 2 for n in apoios]
    n0 = next(n for n, (x, y, z) in enumerate(m.nos) if np.isclose(x, 0) and np.isclose(y, 0) and np.isclose(z, 0))
    nl = next(n for n, (x, y, z) in enumerate(m.nos) if np.isclose(x, L) and np.isclose(y, 0) and np.isclose(z, 0))
    fix += [3 * n0, 3 * n0 + 1, 3 * nl + 1]
    u = so.resolver_com_fixos(K, F, fix)
    I = b * h ** 3 / 12
    G = E / (2 * (1 + NU))
    w = 5 * q * L ** 4 / (384 * E * I) + q * L ** 2 / (8 * 5 / 6 * G * b * h)
    meio = [n for n, (x, y, z) in enumerate(m.nos) if np.isclose(x, L / 2) and np.isclose(z, h / 2)]
    assert -np.mean(u[[3 * n + 2 for n in meio]]) == pytest.approx(w, rel=0.03)
    sig = so.tensoes_nos(m, u, E, NU)
    fundo = [n for n, (x, y, z) in enumerate(m.nos) if np.isclose(x, L / 2) and np.isclose(z, 0)]
    assert np.mean(sig[fundo, 0]) == pytest.approx(q * L ** 2 / 8 / (b * h ** 2 / 6), rel=0.03)


def _bloco4(fck=25.0, k=None):
    est = tuple(Estaca(f"E{i}", x, y, 0.40, rigidez_axial=k) for i, (x, y) in
                enumerate([(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)], 1))
    return Bloco("B4", ((-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95)), 0.80, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),), fck=fck)


def test_bloco_simetrico_reacoes_iguais():
    b = _bloco4()
    N = 2000.0
    r = so.calcular(b, Carregamento("c", {"P1": Esforcos(N=N)}), passo=0.1)
    W = 25.0 * 1.9 * 1.9 * 0.8
    assert sum(rz for _rx, _ry, rz in r.reacoes.values()) == pytest.approx(N + W, rel=1e-6)
    for rz in (v[2] for v in r.reacoes.values()):
        assert rz == pytest.approx((N + W) / 4, rel=1e-6)
    assert r.residuo < 1e-6


def test_bloco_rigido_sobre_molas_e_nokkentved():
    b = _bloco4(k=2e4)
    N, Mx, My = 2000.0, 150.0, 300.0
    r = so.calcular(b, Carregamento("c", {"P1": Esforcos(N=N, Mx=Mx, My=My)}, com_peso_proprio=False),
                    passo=0.1)
    # Nokkentved: Ri = N/4 + My·xi/Σx² − Mx·yi/Σy², Σx² = Σy² = 4·0,6² = 1,44 (My > 0 comprime +x; Mx > 0, −y)
    for e in b.estacas:
        esperado = N / 4 + My * e.x / 1.44 - Mx * e.y / 1.44
        assert r.reacoes[e.id][2] == pytest.approx(esperado, rel=5e-3)


def test_secao_na_face_do_pilar_e_estatica():
    b = _bloco4()
    N = 2000.0
    r = so.calcular(b, Carregamento("c", {"P1": Esforcos(N=N)}), passo=0.1)
    s = so.secao(r, "x", 0.20)                    # face do pilar 40 × 40
    R = (N + 25.0 * 1.9 * 1.9 * 0.8) / 4          # cada estaca (teste anterior)
    Wd = 25.0 * 1.9 * 0.8 * (0.95 - 0.20)         # peso além do corte
    # parte x > 0,20: duas estacas em x = 0,6 (para cima) e o peso no centroide x = 0,575 (para baixo)
    V = 2 * R - Wd
    M = 2 * R * (0.6 - 0.20) - Wd * (0.575 - 0.20)   # traciona o fundo
    assert s.cortante == pytest.approx(V, rel=0.03)
    assert s.momento == pytest.approx(M, rel=0.03)
    assert s.normal == pytest.approx(0.0, abs=0.01 * V)
    assert s.tracao > 0 and s.z_tracao < 0.4 < s.z_compressao


def test_secao_entre_linhas_e_na_face_oposta():
    """Mesmo bloco: x = −0,20 (face esquerda) é o espelho de x = +0,20 (V troca de sinal, M igual); y = 0,20 igual a
    x = 0,20 por simetria; x = 0,33 (entre as linhas 0,30 e 0,40 da malha, fora da cabeça das estacas, que vai de 0,40
    a 0,80) segue a estática da parte x > 0,33: V = 2R − W(0,33…0,95), M = 2R·(0,6 − 0,33) − W·(0,64 − 0,33)."""
    b = _bloco4()
    N = 2000.0
    r = so.calcular(b, Carregamento("c", {"P1": Esforcos(N=N)}), passo=0.1)
    R = (N + 25.0 * 1.9 * 1.9 * 0.8) / 4
    d, e, f = so.secao(r, "x", 0.20), so.secao(r, "x", -0.20), so.secao(r, "y", 0.20)
    assert e.cortante == pytest.approx(-d.cortante, rel=1e-6)
    assert e.momento == pytest.approx(d.momento, rel=1e-6)
    assert f.cortante == pytest.approx(d.cortante, rel=1e-6)
    assert f.momento == pytest.approx(d.momento, rel=1e-6)
    assert 0.30 in np.round(r.malha.xs, 6) and 0.40 in np.round(r.malha.xs, 6)
    W = 25.0 * 1.9 * 0.8 * (0.95 - 0.33)
    s = so.secao(r, "x", 0.33)
    assert s.cortante == pytest.approx(2 * R - W, rel=0.03)
    assert s.momento == pytest.approx(2 * R * 0.27 - W * 0.31, rel=0.03)


@pytest.mark.parametrize("caso,pontos,esperado", [
    ("B05P01", [(-1.6, 1.6), (1.6, 1.6), (0.0, 0.0), (-1.6, -1.6), (1.6, -1.6)],
     {"E1": 2043.8, "E2": 2043.8, "E3": 3122.4, "E4": 2043.8, "E5": 2043.8}),
    ("B09P01", [(x, y) for y in (1.6, 0.0, -1.6) for x in (-1.6, 0.0, 1.6)],
     {"E1": 1031.2, "E2": 1341.8, "E3": 1031.2, "E4": 1341.8, "E5": 1856.0, "E6": 1341.8, "E7": 1031.2,
      "E8": 1341.8, "E9": 1031.2}),
])
def test_bavaresco_2016_reacoes_do_mef_solido(caso, pontos, esperado):
    """Oráculo de literatura: Bavaresco, *Blocos sobre estacas com pilares de geometria complexa* (2016), §3.1-3.4 e
    tab. 4.1-4.3: bloco 4,20 × 4,20 × 2,00 m (modelado com 2,00), estacas 60 × 60 a 1,60 m entre eixos, 1,0 m de
    comprimento com a base engastada, pilar P01 100 × 100 centrado, E = 28 GPa, ν = 0,2, Nd = 10 000 kN numa casca
    rígida com a forma do pilar, peso próprio × 1,4 (bloco 1234,8 kN; estacas 63,0 kN, 12,6 kN por estaca no B05 e
    7,0 kN no B09, que somamos às reações do topo). SAP2000, sólidos de 10 cm. Reações publicadas (kN) acima.
    Aqui a estaca é mola axial EA/L, rotação 4EI/L e transversal 12EI/L³ (engaste na base, L = 1 m), cabeça como
    disco rígido 60 × 60; malha de 20 cm. Tolerância de 3 %: modelos de estaca diferentes (sólido deformável × disco
    rígido sobre molas) e malhas diferentes; a soma confere exata."""
    from estructo.fundacoes.blocos.contrato import estaca_poligonal
    Ec, I = 28e6, 0.6 ** 4 / 12
    sq = ((-0.3, -0.3), (0.3, -0.3), (0.3, 0.3), (-0.3, 0.3))
    est = tuple(estaca_poligonal(f"E{i}", x, y, sq, rigidez_axial=Ec * 0.36, rigidez_rotacao=4 * Ec * I,
                                 rigidez_transversal=12 * Ec * I) for i, (x, y) in enumerate(pontos, 1))
    b = Bloco(caso, ((-2.1, -2.1), (2.1, -2.1), (2.1, 2.1), (-2.1, 2.1)), 2.0, est,
              (PilarNoBloco("P01", 0.0, 0.0, retangulo(1.0, 1.0)),), fck=25.0)
    r = so.calcular(b, Carregamento("c", {"P01": Esforcos(N=10000.0)}, fator_peso_proprio=1.4), passo=0.2, modulo=Ec)
    peso_estaca = 25.0 * 0.36 * 1.0 * 1.4
    for i, R in esperado.items():
        assert r.reacoes[i][2] + peso_estaca == pytest.approx(R, rel=0.03), i
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(10000 + 1234.8, rel=1e-6)
