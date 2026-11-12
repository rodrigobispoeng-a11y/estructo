"""Ensaio do ADR-0009 (G04, protótipo em tools/ensaio_solver): kernel linear de barras espaciais contra fórmulas
clássicas de vigas calculadas à mão (balanço, biengastada, torção uniforme) e equilíbrio (casos do tipo CT-01 a
CT-03). Não é resultado do Estructo.

Convenção (proposta do ADR-0009, unifica a D-92): x local de i para j, z local = v_ref projetado, y = z × x; Iy em
torno do y local e Iz em torno do z local, como em `geometria.secoes`. Viga de concreto ao longo de X com v_ref = Z:
E = 25 GPa = 2,5e7 kN/m², G = E / 2,4 (ν = 0,2), seção b = 0,20 × h = 0,50: A = 0,1, Iy = 0,20·0,5³/12 = 2,0833e-3
(flexão vertical), Iz = 0,5·0,2³/12 = 3,3333e-4 (flexão horizontal), J = 0,249·0,5·0,2³ (qualquer valor serve; só
entra na conta à mão). L = 4 m.
"""
import math

import numpy as np
import pytest

from estructo.geometria import secoes
from tools.ensaio_solver.kernel import Barra, Modelo, resolver

E, G = 2.5e7, 2.5e7 / 2.4
A, IY, IZ, J = 0.1, 0.2 * 0.5 ** 3 / 12, 0.5 * 0.2 ** 3 / 12, 0.249 * 0.5 * 0.2 ** 3
L = 4.0
ENGASTE = (True,) * 6


def _balanco(direcao=(1.0, 0.0, 0.0), v_ref=(0.0, 0.0, 1.0), carga=(0, 0, 0, 0, 0, 0), iy=IY, iz=IZ):
    xj = tuple(L * c for c in direcao)
    m = Modelo([(0.0, 0.0, 0.0), xj], [Barra(0, 1, E, G, A, iy, iz, J, v_ref)], {0: ENGASTE}, {1: carga})
    return resolver(m)


def test_balanco_axial_flexao_nos_dois_planos_e_torcao():
    """Ponta do balanço ao longo de X (y local = Y, z local = Z): N = 10 → δx = NL/EA; Pz = 10 (vertical) → δz =
    PL³/3EIy e θy = −PL²/2EIy; Py = 10 → δy = PL³/3EIz e θz = PL²/2EIz; T = 5 → φ = TL/GJ. Reação no engaste: −P e
    momento P·L."""
    u, r, _ = _balanco(carga=(10.0, 0, 0, 0, 0, 0))
    assert u[1, 0] == pytest.approx(10 * L / (E * A), rel=1e-12)
    u, r, _ = _balanco(carga=(0, 0, 10.0, 0, 0, 0))
    assert u[1, 2] == pytest.approx(10 * L ** 3 / (3 * E * IY), rel=1e-12)
    assert u[1, 4] == pytest.approx(-10 * L ** 2 / (2 * E * IY), rel=1e-12)
    assert r[0, 2] == pytest.approx(-10.0, rel=1e-12) and r[0, 4] == pytest.approx(10.0 * L, rel=1e-12)
    u, r, _ = _balanco(carga=(0, 10.0, 0, 0, 0, 0))
    assert u[1, 1] == pytest.approx(10 * L ** 3 / (3 * E * IZ), rel=1e-12)
    assert u[1, 5] == pytest.approx(10 * L ** 2 / (2 * E * IZ), rel=1e-12)
    u, r, _ = _balanco(carga=(0, 0, 0, 5.0, 0, 0))
    assert u[1, 3] == pytest.approx(5 * L / (G * J), rel=1e-12)


def test_viga_com_a_secao_do_contrato_flete_com_a_inercia_forte():
    """Seção retangular b = 0,20, h = 0,50 de `geometria.secoes` (iy = b·h³/12, a forte) numa viga com v_ref = Z, como
    o gerador grava: a carga vertical usa b·h³/12 = 2,0833e-3 (δ = PL³/3EI = 640 / (3 · 2,5e7 · 2,0833e-3) =
    4,096e-3 m)."""
    pr = secoes.propriedades("retangular", {"b": 0.2, "h": 0.5})
    u, _r, _e = _balanco(carga=(0, 0, -10.0, 0, 0, 0), iy=pr.iy, iz=pr.iz)
    assert pr.iy == pytest.approx(0.2 * 0.5 ** 3 / 12, rel=1e-12)
    assert u[1, 2] == pytest.approx(-4.096e-3, rel=1e-12)


def test_balanco_girado_invariante():
    """Mesmo balanço ao longo de (1, 1, 1)/√3, v_ref = Z, carga de 10 no y local: a flecha na direção da carga é a
    mesma PL³/3EIz (CT-02, invariância) e nada sai no z local."""
    d = np.array([1.0, 1.0, 1.0]) / math.sqrt(3)
    vz = np.array([0.0, 0.0, 1.0])
    z = vz - (vz @ d) * d
    z /= np.linalg.norm(z)
    y = np.cross(z, d)                                  # y local da barra
    u, _r, _e = _balanco(tuple(d), tuple(vz), tuple(10.0 * y) + (0, 0, 0))
    delta = 10 * L ** 3 / (3 * E * IZ)
    assert u[1, :3] @ y == pytest.approx(delta, rel=1e-12)
    assert abs(u[1, :3] @ z) <= 1e-12 * delta


def test_biengastada_com_carga_no_meio():
    """Duas barras de L/2, carga vertical P = 20 no meio (CT-03): δ = PL³/192EIy, momento nas pontas PL/8 e no meio
    PL/8, reações P/2."""
    P = 20.0
    m = Modelo([(0.0, 0.0, 0.0), (L / 2, 0.0, 0.0), (L, 0.0, 0.0)],
               [Barra(0, 1, E, G, A, IY, IZ, J), Barra(1, 2, E, G, A, IY, IZ, J)],
               {0: ENGASTE, 2: ENGASTE}, {1: (0, 0, -P, 0, 0, 0)})
    u, r, esf = resolver(m)
    assert u[1, 2] == pytest.approx(-P * L ** 3 / (192 * E * IY), rel=1e-12)
    assert r[0, 2] == pytest.approx(P / 2, rel=1e-12) and r[2, 2] == pytest.approx(P / 2, rel=1e-12)
    assert abs(r[0, 4]) == pytest.approx(P * L / 8, rel=1e-12)
    assert abs(esf[0][10]) == pytest.approx(P * L / 8, rel=1e-12)


def test_portico_espacial_em_equilibrio():
    """Pórtico espacial pequeno (CT-03): quatro pilares de 3 m engastados (v_ref = Y, referência do z local) e quatro
    vigas de 4 m no topo (v_ref = Z), carga horizontal de 10 em x e vertical de 40 num canto. Oráculo: equilíbrio
    global (soma das reações = −cargas; momento em torno da origem nulo). Só confere equilíbrio, não a rigidez."""
    h, a = 3.0, 4.0
    nos = [(0, 0, 0), (a, 0, 0), (a, a, 0), (0, a, 0), (0, 0, h), (a, 0, h), (a, a, h), (0, a, h)]
    barras = [Barra(k, k + 4, E, G, A, IY, IZ, J, (0.0, 1.0, 0.0)) for k in range(4)]
    barras += [Barra(4 + k, 4 + (k + 1) % 4, E, G, A, IY, IZ, J) for k in range(4)]
    cargas = {6: (10.0, 0.0, -40.0, 0, 0, 0)}
    u, r, _ = resolver(Modelo(nos, barras, {k: ENGASTE for k in range(4)}, cargas))
    assert r[:, :3].sum(axis=0) == pytest.approx([-10.0, 0.0, 40.0], abs=1e-9)
    m_total = sum(np.cross(nos[k], r[k, :3]) + r[k, 3:] for k in range(4)) + np.cross(nos[6], [10.0, 0.0, -40.0])
    assert m_total == pytest.approx([0.0, 0.0, 0.0], abs=1e-9)
    assert u[6, 0] > 0
