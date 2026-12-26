"""S.2c: casos elementares CT-03 e CT-04 (docs/validacao/casos/ROTEIROS-E8.md, seção 3) no núcleo do solver, com dois
oráculos: a solução feita à mão (fórmulas de pórtico biengastado e rigidez do diafragma montada à mão) e o PyNite
(PyNiteFEA 3.2.1, MIT, só nos testes; ADR-0009) como segundo cálculo independente.

Geometria e cargas do roteiro: pilares 20 × 60 cm com 3,00 m, engastados; vigas 20 × 50 cm; C30 com agregado granito,
Ecs = 0,875 · 5600 · √30 = 26 838,4 MPa (NBR 6118:2023 8.2.8), Gc = Ecs/2,4 (8.2.9); 2,0 tf/m nas vigas e 1,0 tf
horizontal (CT-03); 2,0 tf no centro do diafragma, com e sem excentricidade de 15 % (CT-04). 1 tf = 9,80665 kN (D-17).

Eixos do PyNite: Y global vertical; barra vertical flete em X com Iz e em Z com Iy (conferido no
`test_convencao_do_pynite` com o balanço clássico δ = PL³/3EI); barra horizontal flete na vertical com Iz (conferido
indiretamente: com as inércias destrocadas a comparação a 1e-7 falha). O modelo vai ao PyNite
girado, (x, y, z) do Estructo → (Z, X, Y) do PyNite (rotação, não reflexão: os sinais se mantêm), e as inércias vão
trocadas: (Iy, Iz) do PyNite = (Iz, Iy) do Estructo.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from Pynite import FEModel3D

from estructo.analitico.solver import nucleo as nu

TF = 9.80665
E = 0.875 * 5600.0 * math.sqrt(30.0) * 1000.0            # kN/m²
G = E / 2.4
H = 3.0
PRESO = (True,) * 6


def _retangulo(b, h):
    """Seção b × h com b no y local e h no z local: A, Iy = b·h³/12, Iz = h·b³/12 e J de Saint-Venant aproximado,
    J = a·c³·[1/3 − 0,21·(c/a)·(1 − c⁴/(12a⁴))] (Young & Budynas, *Roark's Formulas*, 7.ª ed., tabela 10.7); o mesmo J
    vai aos dois programas e à conta à mão."""
    a, c = max(b, h), min(b, h)
    j = a * c ** 3 * (1 / 3 - 0.21 * c / a * (1 - c ** 4 / (12 * a ** 4)))
    return b * h, b * h ** 3 / 12, h * b ** 3 / 12, j


PILAR = _retangulo(0.60, 0.20)      # v_ref = Y: y local = X (lado de 60 em X), z local = Y
VIGA = _retangulo(0.20, 0.50)       # v_ref = Z: y local horizontal (largura 20), z local vertical (altura 50)


def _pilar(i, j, sec=PILAR, **kw):
    a, iy, iz, jt = sec
    return nu.Elemento(i, j, E, G, a, iy, iz, jt, v_ref=(0.0, 1.0, 0.0), **kw)


def _viga(i, j, q=0.0, sec=VIGA, **kw):
    a, iy, iz, jt = sec
    return nu.Elemento(i, j, E, G, a, iy, iz, jt, v_ref=(0.0, 0.0, 1.0), q=(0.0, 0.0, -q), **kw)


# --- PyNite como segundo cálculo -------------------------------------------------------------------------------------
GL_PYNITE = {0: "DZ", 1: "DX", 2: "DY", 3: "RZ", 4: "RX", 5: "RY"}    # GL do Estructo → GL do PyNite


def _para_pynite(p: nu.Problema) -> FEModel3D:
    m = FEModel3D()
    for k, (x, y, z) in enumerate(p.nos):
        m.add_node(f"N{k}", y, z, x)
    m.add_material("C30", E, G, 0.2, 0.0)
    for k, el in enumerate(p.elementos):
        assert el.v_ref in ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0)) and el.offset_i == el.offset_j == (0.0, 0.0, 0.0)
        m.add_section(f"S{k}", el.a, el.iz, el.iy, el.jt)
        m.add_member(f"M{k}", f"N{el.i}", f"N{el.j}", "C30", f"S{k}")
        rotula = (False, False, False, False, True, True)             # só a rótula de flexão nos dois planos
        if any(el.lib_i) or any(el.lib_j):
            assert el.lib_i in (nu.SEM, rotula) and el.lib_j in (nu.SEM, rotula)
            m.def_releases(f"M{k}", Ryi=el.lib_i == rotula, Rzi=el.lib_i == rotula,
                           Ryj=el.lib_j == rotula, Rzj=el.lib_j == rotula)
        if el.q != (0.0, 0.0, 0.0):
            assert el.q[0] == el.q[1] == 0.0
            m.add_member_dist_load(f"M{k}", "FY", el.q[2], el.q[2])
    for no, r in p.restricoes.items():
        kw = {f"support_{GL_PYNITE[g]}": bool(r[g]) for g in range(6)}
        m.def_support(f"N{no}", **kw)
    for no, ks in p.molas.items():
        for g in range(6):
            if ks[g]:
                m.def_support_spring(f"N{no}", GL_PYNITE[g], ks[g])
    for no, f in p.cargas.items():
        for g in range(6):
            if f[g]:
                m.add_node_load(f"N{no}", GL_PYNITE[g].replace("D", "F").replace("R", "M"), f[g])
    m.analyze_linear()
    return m


def _comparar(p: nu.Problema, r: nu.Resultado, rel=1e-7) -> None:
    """Deslocamentos e reações de todos os nós, Estructo × PyNite. rel = 1e-7: os dois resolvem o mesmo modelo de
    Euler-Bernoulli em precisão dupla; a diferença é só de arredondamento."""
    m = _para_pynite(p)
    c = "Combo 1"
    escala_u = max(abs(v) for d in r.deslocamentos for v in d)
    escala_r = max(abs(v) for d in r.reacoes for v in d)
    for k in range(len(p.nos)):
        n = m.nodes[f"N{k}"]
        for g in range(6):
            nome = GL_PYNITE[g]
            assert r.deslocamentos[k][g] == pytest.approx(getattr(n, nome)[c], rel=rel, abs=rel * escala_u)
            if k in p.restricoes and p.restricoes[k][g]:
                reac = getattr(n, "Rxn" + nome.replace("D", "F").replace("R", "M"))[c]
                assert r.reacoes[k][g] == pytest.approx(reac, rel=rel, abs=rel * escala_r)


def test_convencao_do_pynite():
    """Balanço vertical de 3 m no PyNite, P = 10 kN no topo: em X flete com Iz, em Z com Iy (δ = PL³/3EI)."""
    for direcao, inercia in (("FX", 4e-3), ("FZ", 1e-3)):
        m = FEModel3D()
        m.add_node("a", 0, 0, 0)
        m.add_node("b", 0, H, 0)
        m.add_material("c", E, G, 0.2, 0.0)
        m.add_section("s", 0.1, 1e-3, 4e-3, 1e-3)
        m.add_member("m", "a", "b", "c", "s")
        m.def_support("a", *(True,) * 6)
        m.add_node_load("b", direcao, 10.0)
        m.analyze_linear()
        d = getattr(m.nodes["b"], "D" + direcao[1])["Combo 1"]
        assert d == pytest.approx(10.0 * H ** 3 / (3 * E * inercia), rel=1e-12)


# --- CT-03 -----------------------------------------------------------------------------------------------------------
def _portico_plano(area_grande=False, **cargas):
    """Pilares em x = 0 e x = 6, base engastada, viga em z = 3. Nós: 0 e 1 bases, 2 e 3 topos."""
    pil, vig = PILAR, VIGA
    if area_grande:                                    # despreza o encurtamento, como as fórmulas clássicas
        pil, vig = (1.0e3,) + PILAR[1:], (1.0e3,) + VIGA[1:]
    nos = [(0.0, 0.0, 0.0), (6.0, 0.0, 0.0), (0.0, 0.0, H), (6.0, 0.0, H)]
    els = [_pilar(0, 2, pil), _pilar(1, 3, pil), _viga(2, 3, cargas.get("q", 0.0), vig)]
    return nu.Problema(nos, els, {0: PRESO, 1: PRESO}, cargas.get("nos", {}))


def test_ct03_portico_plano_carga_na_viga():
    """Pórtico biengastado, q = 2 tf/m no vão L = 6 entre eixos, h = 3. Pilar com I1 = 0,20·0,60³/12 = 3,6e-3 no plano
    do pórtico (o lado de 60 na direção da viga), viga com I2 = 0,20·0,50³/12 = 2,0833e-3; k = (I2/I1)·(h/L) = 0,2894.
    Fórmulas do pórtico biengastado com carga uniforme na viga (A. Kleinlogel, *Rigid Frame Formulas*, tradução da
    12.ª ed. alemã, Ungar, 1952), conferidas pelo método da inclinação-deflexão sem encurtamento (giros θB = −θC por
    simetria, sem deslocamento lateral; limites k → 0: M_nó = qL²/12 e k → ∞: M_nó → 0): M_base = qL²/(12(k + 2)), M_nó = qL²/(6(k + 2)), H = qL²/(4h(k + 2)), V = qL/2."""
    q, L = 2.0 * TF, 6.0
    k = (VIGA[1] / PILAR[2]) * (H / L)
    r = nu.resolver(_portico_plano(area_grande=True, q=q))
    m_base, h_base = q * L ** 2 / (12 * (k + 2)), q * L ** 2 / (4 * H * (k + 2))
    for no, sinal in ((0, 1.0), (1, -1.0)):
        rx, _ry, rz, _mx, my, _mz = r.reacoes[no]
        assert rz == pytest.approx(q * L / 2, rel=1e-6)
        assert sinal * rx == pytest.approx(h_base, rel=1e-5)        # as bases empurram os pilares para dentro
        # sinal pelo equilíbrio do pilar da esquerda em torno do topo: M_topo = M_base − H·h; com H·h = 3·M_base
        # (H = qL²/(4h(k+2))), M_topo = −2·M_base, o ponto de inflexão do pilar; M_base positivo em Y à esquerda
        assert sinal * my == pytest.approx(m_base, rel=1e-5)
    # momento no nó, na ponta da viga: M_nó = 2·M_base em módulo (Σ no pilar: M_nó = H·h − M_base)
    assert abs(r.esforcos[2][4]) == pytest.approx(q * L ** 2 / (6 * (k + 2)), rel=1e-5)


def test_ct03_portico_plano_horizontal():
    """1 tf em X no topo do pilar da esquerda. Kleinlogel (idem), carga horizontal no nível da viga, conferida pela
    inclinação-deflexão (limites k → 0: M_base = Ph/2; k → ∞: M_base = Ph/4):
    M_base = (Ph/2)·(3k + 1)/(6k + 1) nas duas bases, cortante P/2 em cada pilar e V = (Ph − 2·M_base)/L."""
    P, L = 1.0 * TF, 6.0
    k = (VIGA[1] / PILAR[2]) * (H / L)
    r = nu.resolver(_portico_plano(area_grande=True, nos={2: (P, 0.0, 0.0, 0.0, 0.0, 0.0)}))
    m_base = P * H / 2 * (3 * k + 1) / (6 * k + 1)
    for no in (0, 1):
        assert r.reacoes[no][0] == pytest.approx(-P / 2, rel=1e-5)
        assert r.reacoes[no][4] == pytest.approx(-m_base, rel=1e-5)
    assert r.reacoes[1][2] == pytest.approx((P * H - 2 * m_base) / L, rel=1e-5)
    assert r.reacoes[0][2] == pytest.approx(-(P * H - 2 * m_base) / L, rel=1e-5)


def test_ct03_portico_plano_pynite():
    """O plano com as áreas reais (com encurtamento) e as duas cargas juntas: Estructo e PyNite iguais."""
    p = _portico_plano(q=2.0 * TF, nos={2: (1.0 * TF, 0.0, 0.0, 0.0, 0.0, 0.0)})
    _comparar(p, nu.resolver(p))


def _portico_espacial(q=2.0 * TF, cargas=None, lib=None, molas=None, restricoes=None):
    """4 pilares em (0; 0), (6; 0), (6; 4), (0; 4), base engastada, 4 vigas no topo (z = 3)."""
    planta = [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)]
    nos = [(x, y, 0.0) for x, y in planta] + [(x, y, H) for x, y in planta]
    els = [_pilar(k, k + 4) for k in range(4)]
    for k in range(4):
        i, j = 4 + k, 4 + (k + 1) % 4
        kw = (lib or {}).get(k, {})
        els.append(_viga(i, j, q, **kw))
    rest = {k: PRESO for k in range(4)}
    rest.update(restricoes or {})
    return nu.Problema(nos, els, rest, cargas or {}, molas or {})


def test_ct03_portico_espacial():
    """Espacial: só por equilíbrio global (roteiro) e pelo PyNite. Cargas: 2 tf/m nas 4 vigas (perímetro 20 m) e
    1 tf em X num canto do topo: ΣRz = 40 tf, ΣRx = −1 tf, ΣRy = 0."""
    p = _portico_espacial(cargas={6: (1.0 * TF, 0.0, 0.0, 0.0, 0.0, 0.0)})
    r = nu.resolver(p)
    soma = np.sum(r.reacoes, axis=0)
    assert soma[2] == pytest.approx(2.0 * TF * 20.0, rel=1e-9)
    assert soma[0] == pytest.approx(-1.0 * TF, rel=1e-9)
    assert soma[1] == pytest.approx(0.0, abs=1e-9)
    _comparar(p, r)


# --- CT-04 -----------------------------------------------------------------------------------------------------------
def test_ct04_viga_articulada_e_pilar_em_mola():
    """Espacial do CT-03 com a viga de (0; 0) a (6; 0) articulada na ponta j (giros de flexão liberados) e o pilar de
    (6; 4) com a base em mola de translação em X (5 000 kN/m), no lugar do engaste em UX. Estructo × PyNite."""
    lib = {0: {"lib_j": (False, False, False, False, True, True)}}
    p = _portico_espacial(cargas={6: (2.0 * TF, 0.0, 0.0, 0.0, 0.0, 0.0)}, lib=lib,
                          restricoes={2: (False, True, True, True, True, True)},
                          molas={2: (5000.0, 0.0, 0.0, 0.0, 0.0, 0.0)})
    r = nu.resolver(p)
    assert r.esforcos[4][10] == pytest.approx(0.0, abs=1e-9)        # momento nulo na rótula
    assert r.esforcos[4][11] == pytest.approx(0.0, abs=1e-9)
    assert r.reacoes[2][0] == pytest.approx(-5000.0 * r.deslocamentos[2][0], rel=1e-12)
    _comparar(p, r)


def test_ct04_modelo_do_roteiro():
    """O modelo do roteiro inteiro: o espacial do CT-03 com o pavimento como diafragma (mestre no centro, (3; 2; 3)),
    a viga de (0; 0) a (6; 0) articulada na ponta j e o pilar de (6; 4) com a base em mola de 5 000 kN/m em X; 2 tf em
    X no centro, com e sem excentricidade de 15 % de 4 m (a dimensão perpendicular à força; leitura do roteiro, que não
    diz a base). Sem oráculo fechado: os nós do pavimento seguem o corpo rígido do mestre, a mola faz −k·u e a soma das
    reações em X equilibra a carga."""
    lib = {0: {"lib_j": (False, False, False, False, True, True)}}
    plano = (True, True, False, False, False, True)
    for e in (0.0, 0.15):
        base = _portico_espacial(q=0.0, lib=lib, restricoes={2: (False, True, True, True, True, True)},
                                 molas={2: (5000.0, 0.0, 0.0, 0.0, 0.0, 0.0)})
        F = 2.0 * TF
        p = nu.Problema(base.nos + [(3.0, 2.0, H)], base.elementos, base.restricoes,
                        {8: (F, 0.0, 0.0, 0.0, 0.0, -F * e * 4.0)}, base.molas, {8: plano},
                        [nu.Ligacao(8, 4 + k, plano) for k in range(4)])
        r = nu.resolver(p)
        U, V, theta = r.deslocamentos[8][0], r.deslocamentos[8][1], r.deslocamentos[8][5]
        for k in range(4):
            x, y = p.nos[4 + k][0] - 3.0, p.nos[4 + k][1] - 2.0
            assert r.deslocamentos[4 + k][0] == pytest.approx(U - theta * y, rel=1e-9, abs=1e-15)
            assert r.deslocamentos[4 + k][1] == pytest.approx(V + theta * x, rel=1e-9, abs=1e-15)
        assert sum(rr[0] for rr in r.reacoes) == pytest.approx(-F, rel=1e-9)
        assert r.reacoes[2][0] == pytest.approx(-5000.0 * r.deslocamentos[2][0], rel=1e-12)
        assert r.esforcos[4][10] == pytest.approx(0.0, abs=1e-9)


def _diafragma(excentricidade=0.0, mola=None):
    """CT-04 sem as vigas: 4 pilares em balanço com os topos escravos de um mestre no centro (3; 2; 3), em UX, UY e
    RZ. Carga de 2 tf em X no mestre, a uma distância e·4 m em Y do centro (momento Mz = −F·e·4)."""
    planta = [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)]
    nos = [(x, y, 0.0) for x, y in planta] + [(x, y, H) for x, y in planta] + [(3.0, 2.0, H)]
    els = [_pilar(k, k + 4) for k in range(4)]
    plano = (True, True, False, False, False, True)
    lig = [nu.Ligacao(8, 4 + k, plano) for k in range(4)]
    F = 2.0 * TF
    rest = {k: PRESO for k in range(4)}
    molas = {}
    if mola is not None:
        rest[0] = (False, True, True, True, True, True)
        molas[0] = (mola, 0.0, 0.0, 0.0, 0.0, 0.0)
    p = nu.Problema(nos, els, rest, {8: (F, 0.0, 0.0, 0.0, 0.0, -F * excentricidade * 4.0)}, molas,
                    {8: plano}, lig)
    return p, F


def _rigidez_a_mao(mola=None):
    """Rigidez do diafragma montada à mão. Balanço de topo livre para girar em flexão: k = 3EI/h³. Em X o pilar flete
    com I = 0,20·0,60³/12 (lado de 60 em X), em Y com 0,60·0,20³/12. Mola em série na base do pilar 0:
    1/k = 1/k_pilar + 1/k_mola. Torção de cada pilar GJ/h. Com u_i = U − θ·y_i e v_i = V + θ·x_i (x_i, y_i a partir do
    mestre): [Σkx, −Σkx·y; −Σkx·y, Σkx·y² + Σky·x² + ΣGJ/h]·[U; θ] = [Fx; Mz] (V desacoplado por simetria em x)."""
    kx = 3 * E * PILAR[2] / H ** 3
    ky = 3 * E * PILAR[1] / H ** 3
    pos = [(-3.0, -2.0), (3.0, -2.0), (3.0, 2.0), (-3.0, 2.0)]
    kxs = [kx] * 4
    if mola is not None:
        kxs[0] = 1.0 / (1.0 / kx + 1.0 / mola)
    gj = G * PILAR[3] / H
    K = np.array([[sum(kxs), -sum(k * y for k, (_x, y) in zip(kxs, pos))],
                  [-sum(k * y for k, (_x, y) in zip(kxs, pos)),
                   sum(k * y * y for k, (_x, y) in zip(kxs, pos)) + sum(ky * x * x for x, _y in pos) + 4 * gj]])
    return K, kxs, pos


@pytest.mark.parametrize("excentricidade", [0.0, 0.15])
@pytest.mark.parametrize("mola", [None, 2000.0])
def test_ct04_diafragma(excentricidade, mola):
    p, F = _diafragma(excentricidade, mola)
    r = nu.resolver(p)
    K, kxs, pos = _rigidez_a_mao(mola)
    U, theta = np.linalg.solve(K, [F, -F * excentricidade * 4.0])
    assert r.deslocamentos[8][0] == pytest.approx(U, rel=1e-6)
    assert r.deslocamentos[8][5] == pytest.approx(theta, rel=1e-6, abs=1e-15)
    assert r.deslocamentos[8][1] == pytest.approx(0.0, abs=1e-12)
    for k, (x, y) in enumerate(pos):                 # corpo rígido do diafragma nos topos
        assert r.deslocamentos[4 + k][0] == pytest.approx(U - theta * y, rel=1e-6)
        assert r.deslocamentos[4 + k][1] == pytest.approx(theta * x, rel=1e-6, abs=1e-15)
    if mola is not None:                             # mola em série: a força dela é a cortante do pilar
        f = kxs[0] * (U - theta * pos[0][1])
        assert r.reacoes[0][0] == pytest.approx(-f, rel=1e-6)
        assert r.deslocamentos[0][0] == pytest.approx(f / mola, rel=1e-6)
