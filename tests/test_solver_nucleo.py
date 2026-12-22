"""S.2a: núcleo do solver linear de barras espaciais (ADR-0009). Oráculos: fórmulas clássicas de vigas e de torção
uniforme calculadas à mão em cada teste (CT-01: barra axial, flexão nos dois planos, torção; CT-02: elemento girado,
offsets, carga excêntrica), mais equilíbrio. Nenhum valor tirado da saída do código.

Convenção (ADR-0009, seção D): x local de i para j no trecho deformável, z local = v_ref projetado, y = z × x; Iy em
torno do y local, Iz em torno do z local. Viga ao longo de X com v_ref = Z: E = 2,5e7 kN/m², G = E/2,4, b = 0,20,
h = 0,50: A = 0,1, Iy = 0,2·0,5³/12 = 2,0833e-3 (flexão vertical), Iz = 0,5·0,2³/12 = 3,3333e-4, J = 1e-3. L = 4 m.
"""
import math

import numpy as np
import pytest

from estructo.analitico.solver import nucleo as nu

E, G = 2.5e7, 2.5e7 / 2.4
A, IY, IZ, J = 0.1, 0.2 * 0.5 ** 3 / 12, 0.5 * 0.2 ** 3 / 12, 1.0e-3
L = 4.0
PRESO = (True,) * 6
LIVRE = (False,) * 6


def _el(i, j, **kw):
    base = dict(e=E, g=G, a=A, iy=IY, iz=IZ, jt=J, v_ref=(0.0, 0.0, 1.0))
    base.update(kw)
    return nu.Elemento(i, j, **base)


def _balanco(carga=(0.0,) * 6, **kw):
    p = nu.Problema([(0.0, 0.0, 0.0), (L, 0.0, 0.0)], [_el(0, 1, **kw)], restricoes={0: PRESO}, cargas={1: carga})
    return nu.resolver(p)


def test_ct01_balanco():
    """N = 10 → NL/EA; Pz = 10 → PL³/3EIy, θy = −PL²/2EIy, reação −10 e momento +10L; Py = 10 → PL³/3EIz, θz =
    PL²/2EIz; T = 5 → TL/GJ."""
    r = _balanco((10.0, 0, 0, 0, 0, 0))
    assert r.deslocamentos[1][0] == pytest.approx(10 * L / (E * A), rel=1e-12)
    r = _balanco((0, 0, 10.0, 0, 0, 0))
    assert r.deslocamentos[1][2] == pytest.approx(10 * L ** 3 / (3 * E * IY), rel=1e-12)
    assert r.deslocamentos[1][4] == pytest.approx(-10 * L ** 2 / (2 * E * IY), rel=1e-12)
    assert r.reacoes[0][2] == pytest.approx(-10.0, rel=1e-12) and r.reacoes[0][4] == pytest.approx(10 * L, rel=1e-12)
    r = _balanco((0, 10.0, 0, 0, 0, 0))
    assert r.deslocamentos[1][1] == pytest.approx(10 * L ** 3 / (3 * E * IZ), rel=1e-12)
    assert r.deslocamentos[1][5] == pytest.approx(10 * L ** 2 / (2 * E * IZ), rel=1e-12)
    r = _balanco((0, 0, 0, 5.0, 0, 0))
    assert r.deslocamentos[1][3] == pytest.approx(5 * L / (G * J), rel=1e-12)


def test_carga_distribuida_no_balanco():
    """q = −12 kN/m em Z (global) no balanço: δ = qL⁴/8EIy = −12·256/(8·2,5e7·2,0833e-3) = −7,3728e-3 m; reação
    vertical +qL = 48; momento no engaste: |qL²/2| = 96; esforço cortante na ponta i do elemento = 48."""
    r = _balanco(q=(0.0, 0.0, -12.0))
    assert r.deslocamentos[1][2] == pytest.approx(-12 * L ** 4 / (8 * E * IY), rel=1e-12)
    assert r.reacoes[0][2] == pytest.approx(48.0, rel=1e-12)
    assert abs(r.reacoes[0][4]) == pytest.approx(96.0, rel=1e-12)
    assert abs(r.esforcos[0][2]) == pytest.approx(48.0, rel=1e-12)
    assert abs(r.esforcos[0][8]) == pytest.approx(0.0, abs=1e-9)           # ponta livre sem cortante


def test_biengastada_com_carga_distribuida():
    """Dois elementos de L/2, q = −10 em Z: no meio δ = qL⁴/384EIy; momentos nas pontas qL²/12 = 13,333 e no meio
    qL²/24 = 6,6667; reações qL/2 = 20."""
    q = -10.0
    p = nu.Problema([(0, 0, 0), (L / 2, 0, 0), (L, 0, 0)], [_el(0, 1, q=(0, 0, q)), _el(1, 2, q=(0, 0, q))],
                    restricoes={0: PRESO, 2: PRESO})
    r = nu.resolver(p)
    assert r.deslocamentos[1][2] == pytest.approx(q * L ** 4 / (384 * E * IY), rel=1e-12)
    assert r.reacoes[0][2] == pytest.approx(20.0, rel=1e-12) and r.reacoes[2][2] == pytest.approx(20.0, rel=1e-12)
    assert abs(r.reacoes[0][4]) == pytest.approx(10 * L ** 2 / 12, rel=1e-12)
    assert abs(r.esforcos[0][10]) == pytest.approx(10 * L ** 2 / 24, rel=1e-12)


def test_liberacao_engastada_e_apoiada():
    """Viga engastada em i e com a rotação RY liberada na ponta j, nó j preso: q = −10 em Z. Oráculo (engastada-
    apoiada): momento no engaste qL²/8 = 20, reação no apoio 3qL/8 = 15, no engaste 5qL/8 = 25; momento na ponta
    liberada nulo; rotação da ponta da barra: θ = qL³/48EIy (em módulo) = 10·64/(48·2,5e7·2,0833e-3) = 2,56e-4."""
    p = nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1, q=(0, 0, -10.0), lib_j=(False, False, False, False, True, False))],
                    restricoes={0: PRESO, 1: PRESO})
    r = nu.resolver(p)
    assert abs(r.reacoes[0][4]) == pytest.approx(20.0, rel=1e-12)
    assert r.reacoes[1][2] == pytest.approx(15.0, rel=1e-12) and r.reacoes[0][2] == pytest.approx(25.0, rel=1e-12)
    assert r.esforcos[0][10] == pytest.approx(0.0, abs=1e-9)
    assert abs(r.deslocamentos_locais[0][10]) == pytest.approx(10 * L ** 3 / (48 * E * IY), rel=1e-12)


def test_liberacao_resolvida_de_novo_com_os_mesmos_dados():
    """RR.30: os mesmos `_Dados` resolvidos duas vezes (como na grelha não linear das flechas) dão o mesmo resultado,
    bit a bit, e o da primeira vez é o do oráculo da engastada-apoiada acima (θ = qL³/48EIy na ponta liberada)."""
    p = nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1, q=(0, 0, -10.0), lib_j=(False, False, False, False, True, False))],
                    restricoes={0: PRESO, 1: PRESO})
    dados = nu.dados_dos_elementos(p)
    r1, r2 = nu.resolver(p, dados=dados), nu.resolver(p, dados=dados)
    assert r1.deslocamentos_locais == r2.deslocamentos_locais and r1.esforcos == r2.esforcos
    assert r1.deslocamentos_locais == nu.resolver(p).deslocamentos_locais
    assert abs(r1.deslocamentos_locais[0][10]) == pytest.approx(10 * L ** 3 / (48 * E * IY), rel=1e-12)

def test_offset_rigido_na_ponta_livre():
    """Nó j em x = 4,5 com offset (−0,5; 0; 0): trecho deformável de 0 a 4. P = 10 em Z no nó j. Na ponta deformável:
    força P e momento M = P·0,5. δ_ponta = PL³/3EIy + ML²/2EIy; θ_ponta = PL²/2EIy + ML/EIy (em módulo); no nó:
    δ = δ_ponta + 0,5·θ_ponta. Reação: momento no engaste P·4,5 = 45."""
    P, d = 10.0, 0.5
    p = nu.Problema([(0, 0, 0), (L + d, 0, 0)], [_el(0, 1, offset_j=(-d, 0.0, 0.0))], restricoes={0: PRESO},
                    cargas={1: (0, 0, P, 0, 0, 0)})
    r = nu.resolver(p)
    M = P * d
    delta = P * L ** 3 / (3 * E * IY) + M * L ** 2 / (2 * E * IY)
    teta = P * L ** 2 / (2 * E * IY) + M * L / (E * IY)
    assert r.deslocamentos[1][2] == pytest.approx(delta + d * teta, rel=1e-12)
    assert abs(r.reacoes[0][4]) == pytest.approx(P * (L + d), rel=1e-12)


def test_carga_excentrica_por_offset_gera_torcao():
    """Balanço ao longo de X; nó j deslocado 0,3 em Y do eixo (offset (0; −0,3; 0)); P = 10 em −Z no nó j: torção T =
    P·0,3 = 3 no trecho deformável, φ = TL/GJ; flecha do nó = PL³/3EIy + 0,3·φ (rotação RX leva o nó para baixo)."""
    P, e_ = 10.0, 0.3
    p = nu.Problema([(0, 0, 0), (L, e_, 0)], [_el(0, 1, offset_j=(0.0, -e_, 0.0))], restricoes={0: PRESO},
                    cargas={1: (0, 0, -P, 0, 0, 0)})
    r = nu.resolver(p)
    phi = P * e_ * L / (G * J)
    assert abs(r.deslocamentos[1][3]) == pytest.approx(phi, rel=1e-12)
    assert r.deslocamentos[1][2] == pytest.approx(-(P * L ** 3 / (3 * E * IY) + e_ * phi), rel=1e-12)


def test_elemento_girado_invariante():
    """CT-02: o balanço ao longo de (1, 2, 2)/3 com v_ref = Z e carga de 10 no z local tem a mesma flecha PL³/3EIy
    nessa direção, e a carga distribuída de 12 kN/m no y local dá qL⁴/8EIz."""
    d = np.array([1.0, 2.0, 2.0]) / 3.0
    vz = np.array([0.0, 0.0, 1.0])
    z = vz - (vz @ d) * d
    z /= np.linalg.norm(z)
    y = np.cross(z, d)
    p = nu.Problema([(0, 0, 0), tuple(L * d)], [_el(0, 1)], restricoes={0: PRESO},
                    cargas={1: tuple(10.0 * z) + (0, 0, 0)})
    u = np.array(nu.resolver(p).deslocamentos[1][:3])
    assert u @ z == pytest.approx(10 * L ** 3 / (3 * E * IY), rel=1e-12)
    assert abs(u @ y) <= 1e-12 * abs(u @ z)
    p = nu.Problema([(0, 0, 0), tuple(L * d)], [_el(0, 1, q=tuple(12.0 * y))], restricoes={0: PRESO})
    u = np.array(nu.resolver(p).deslocamentos[1][:3])
    assert u @ y == pytest.approx(12 * L ** 4 / (8 * E * IZ), rel=1e-12)


def test_mola_no_apoio_e_gl_inativos():
    """Balanço com mola vertical k = 1000 kN/m na ponta: δ = P / (k + 3EIy/L³). Grelha (só UZ, RX e RY ativos):
    a mesma resposta vertical, e UX, UY, RZ nulos."""
    P, k = 10.0, 1000.0
    kb = 3 * E * IY / L ** 3
    p = nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1)], restricoes={0: PRESO}, cargas={1: (0, 0, -P, 0, 0, 0)},
                    molas={1: (0, 0, k, 0, 0, 0)})
    r = nu.resolver(p)
    assert r.deslocamentos[1][2] == pytest.approx(-P / (k + kb), rel=1e-12)
    assert r.reacoes[1][2] == pytest.approx(k * P / (k + kb), rel=1e-12)
    grelha = (False, False, True, True, True, False)
    p = nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1)], restricoes={0: PRESO}, cargas={1: (0, 0, -P, 0, 0, 0)},
                    molas={1: (0, 0, k, 0, 0, 0)}, gl_ativos={0: grelha, 1: grelha})
    r2 = nu.resolver(p)
    assert r2.deslocamentos[1][2] == pytest.approx(r.deslocamentos[1][2], rel=1e-12)
    assert r2.deslocamentos[1][0] == 0.0 and r2.deslocamentos[1][5] == 0.0


def test_mecanismo_e_erro():
    """Barra apoiada só num nó com a rotação livre: mecanismo, o solver recusa com erro (sem resultado)."""
    p = nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1)], restricoes={0: (True, True, True, False, False, False)},
                    cargas={1: (0, 0, -1.0, 0, 0, 0)})
    with pytest.raises(nu.Mecanismo):
        nu.resolver(p)


def test_superlu_e_banda_iguais():
    """As duas soluções do ADR-0009 dão o mesmo resultado (pórtico espacial de 4 pilares e 4 vigas) e o equilíbrio
    global fecha: soma das reações = −cargas, momento em torno da origem nulo."""
    h, a = 3.0, 4.0
    nos = [(0, 0, 0), (a, 0, 0), (a, a, 0), (0, a, 0), (0, 0, h), (a, 0, h), (a, a, h), (0, a, h)]
    els = [_el(k, k + 4, v_ref=(0.0, 1.0, 0.0)) for k in range(4)]
    els += [_el(4 + k, 4 + (k + 1) % 4, q=(0, 0, -5.0)) for k in range(4)]
    p = nu.Problema(nos, els, restricoes={k: PRESO for k in range(4)}, cargas={6: (10.0, 0, -40.0, 0, 0, 0)})
    r1, r2 = nu.resolver(p, metodo="banda"), nu.resolver(p, metodo="superlu")
    assert np.allclose(r1.deslocamentos, r2.deslocamentos, rtol=1e-10, atol=1e-14)
    reac = np.array(r1.reacoes)
    total_q = 4 * a * 5.0
    assert reac[:, :3].sum(axis=0) == pytest.approx([-10.0, 0.0, 40.0 + total_q], abs=1e-8)
    momento = sum(np.cross(nos[k], reac[k, :3]) + reac[k, 3:] for k in range(4)) + np.cross(nos[6], [10, 0, -40])
    for k in range(4):                                   # carga das vigas: resultante no meio de cada uma
        meio = (np.array(nos[4 + k]) + np.array(nos[4 + (k + 1) % 4])) / 2
        momento = momento + np.cross(meio, [0, 0, -5.0 * a])
    assert momento == pytest.approx([0.0, 0.0, 0.0], abs=1e-8)


def test_mecanismo_escondido_pela_rotacao():
    """Duas barras colineares engastadas nas pontas, com RY e RZ liberados dos dois lados do nó do meio: a rotação do
    nó perpendicular às barras não tem rigidez. Ao longo de (1, 2, 2)/3 a diagonal sai positiva por arredondamento;
    o solver tem de recusar mesmo sem carga na direção solta (achado do revisor, S.2a)."""
    d = np.array([1.0, 2.0, 2.0]) / 3.0
    lib = (False, False, False, False, True, True)
    for metodo in ("banda", "superlu"):
        p = nu.Problema([(0, 0, 0), tuple(L * d), tuple(2 * L * d)], [_el(0, 1, lib_j=lib), _el(1, 2, lib_i=lib)],
                        restricoes={0: PRESO, 2: PRESO}, cargas={1: (0, 0, -10.0, 0, 0, 0)})
        with pytest.raises(nu.Mecanismo):
            nu.resolver(p, metodo=metodo)


def test_liberacoes_em_rz_e_na_ponta_i():
    """Engastada-apoiada no outro plano: q = −10 em Y (y local), RZ liberado em j: reações 25 (engaste) e 15, Mz no
    engaste qL²/8 = 20. Com RY liberado em i (apoio em i, engaste em j), q = −10 em Z: reações 15 em i e 25 em j."""
    p = nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1, q=(0, -10.0, 0), lib_j=(False,) * 5 + (True,))],
                    restricoes={0: PRESO, 1: PRESO})
    r = nu.resolver(p)
    assert r.reacoes[0][1] == pytest.approx(25.0, rel=1e-12) and r.reacoes[1][1] == pytest.approx(15.0, rel=1e-12)
    assert abs(r.reacoes[0][5]) == pytest.approx(20.0, rel=1e-12)
    p = nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1, q=(0, 0, -10.0), lib_i=(False,) * 4 + (True, False))],
                    restricoes={0: PRESO, 1: PRESO})
    r = nu.resolver(p)
    assert r.reacoes[0][2] == pytest.approx(15.0, rel=1e-12) and r.reacoes[1][2] == pytest.approx(25.0, rel=1e-12)


def test_carga_distribuida_com_offset_na_ponta():
    """Balanço com nó j em 4,5 e offset (−0,5; 0; 0); q = −12 em Z só no trecho deformável (0 a 4): no nó j,
    δ = qL⁴/8EIy + 0,5·qL³/6EIy (ponta deformável mais a rotação vezes o braço)."""
    q, d = -12.0, 0.5
    p = nu.Problema([(0, 0, 0), (L + d, 0, 0)], [_el(0, 1, offset_j=(-d, 0, 0), q=(0, 0, q))], restricoes={0: PRESO})
    r = nu.resolver(p)
    assert r.deslocamentos[1][2] == pytest.approx(q * L ** 4 / (8 * E * IY) + d * q * L ** 3 / (6 * E * IY), rel=1e-12)


def test_nada_ignorado_em_silencio():
    """Carga em GL inativo, mola em GL preso e método desconhecido são erros (ADR-0009, seção C)."""
    grelha = (False, False, True, True, True, False)
    with pytest.raises(ValueError):
        nu.resolver(nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1)], restricoes={0: PRESO},
                                cargas={1: (1.0, 0, 0, 0, 0, 0)}, gl_ativos={0: grelha, 1: grelha}))
    with pytest.raises(ValueError):
        nu.resolver(nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1)], restricoes={0: PRESO},
                                molas={0: (0, 0, 1000.0, 0, 0, 0)}))
    with pytest.raises(ValueError):
        nu.resolver(nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1)], restricoes={0: PRESO},
                                cargas={1: (0, 0, 1.0, 0, 0, 0)}), metodo="qualquer")


def test_pivos_da_superlu_na_coluna_certa():
    """Para matriz simétrica positiva definida com pivô na diagonal, o pivô U_kk não passa da diagonal original da
    mesma coluna (U_kk = a_kk − Σ l²·d ≤ a_kk). Pórtico de 4 pilares e 4 vigas com um nó suspenso por três barras
    rotuladas, uma 10⁶ vezes mais rígida, e mola de rotação: permutação não trivial (achado do revisor, S.2a)."""
    h, a = 3.0, 4.0
    nos = [(0, 0, 0), (a, 0, 0), (a, a, 0), (0, a, 0), (0, 0, h), (a, 0, h), (a, a, h), (0, a, h), (a / 2, a / 2, h + 1)]
    rot = (False, False, False, True, True, True)
    els = [_el(k, k + 4, v_ref=(0.0, 1.0, 0.0)) for k in range(4)]
    els += [_el(4 + k, 4 + (k + 1) % 4, q=(0, 0, -5.0)) for k in range(4)]
    els += [_el(6, 8, e=E * 1e6, lib_j=rot, v_ref=(1.0, 0.0, 0.0)), _el(4, 8, lib_j=rot, v_ref=(1.0, 0.0, 0.0)),
            _el(7, 8, lib_j=rot, v_ref=(1.0, 0.0, 0.0))]
    p = nu.Problema(nos, els, restricoes={k: PRESO for k in range(4)}, cargas={8: (1.0, 2.0, -30.0, 0, 0, 0)},
                    molas={8: (0, 0, 0, 1.0, 1.0, 1.0)})
    livre = np.ones(6 * len(nos), dtype=bool)
    livre[:24] = False
    import scipy.sparse as sp_
    k = np.zeros((6 * len(nos),) * 2)
    for el in els:
        d = nu._Dados(el, nos)
        k[np.ix_(d.gl, d.gl)] += d.t.T @ d.kc @ d.t
    k[np.arange(48, 51) + 3, np.arange(48, 51) + 3] += 1.0
    kl = sp_.csr_matrix(k[np.ix_(livre, livre)])
    lu = nu._lu_simetrica(kl)
    razao = np.abs(lu.U.diagonal()) / kl.diagonal()[np.argsort(lu.perm_c)]
    assert razao.max() <= 1.0 + 1e-9
    r1, r2 = nu.resolver(p, metodo="banda"), nu.resolver(p, metodo="superlu")
    # contraste de rigidez 10⁶: as duas fatorações concordam até o condicionamento (≈ 1e-9 relativo)
    assert np.allclose(r1.deslocamentos, r2.deslocamentos, rtol=1e-6, atol=1e-12)


def test_auto_usa_a_superlu_quando_a_banda_e_larga():
    """Desempenho do processamento global (22/11/2026, ADR-0009: SuperLU «quando a banda ficar larga demais»): uma
    grelha em malha 2D tem banda larga depois do RCM e o "auto" passa à SuperLU; o pórtico pequeno segue na banda. As
    duas soluções coincidem (oráculo: o outro método do ADR, mesmo sistema)."""
    pequeno = nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1)], restricoes={0: PRESO}, cargas={1: (0, 0, -1.0, 0, 0, 0)})
    assert nu.resolver(pequeno).metodo == "banda"
    n = 30                                                   # malha 30 × 30 de barras no plano (grelha)
    nos = [(i * 0.5, j * 0.5, 0.0) for j in range(n + 1) for i in range(n + 1)]
    els = [_el(j * (n + 1) + i, j * (n + 1) + i + 1, q=(0, 0, -1.0)) for j in range(n + 1) for i in range(n)]
    els += [_el(j * (n + 1) + i, (j + 1) * (n + 1) + i, v_ref=(1.0, 0.0, 0.0)) for j in range(n) for i in range(n + 1)]
    cantos = (0, n, n * (n + 1), (n + 1) ** 2 - 1)
    p = nu.Problema(nos, els, restricoes={k: PRESO for k in cantos})
    r = nu.resolver(p)
    assert r.metodo == "superlu"
    assert np.allclose(r.deslocamentos, nu.resolver(p, metodo="banda").deslocamentos, rtol=1e-9, atol=1e-14)
