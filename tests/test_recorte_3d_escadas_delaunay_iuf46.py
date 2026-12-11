"""IU.F46 (11/12/2026): as peças convexas do cortador da laje (recorte 3D das escadas) saem do Delaunay conferido do
GEOS (`triangular_tela`), guardado pelos bits dos anéis. Oráculo à mão: as peças cobrem exatamente a planta da laje
(contorno em L menos as cubetas de 0,6 × 0,6 m), cada uma com as duas tampas e três lados unitários."""
from __future__ import annotations

import numpy as np

from estructo.geometria import recorte_malha, triangulacao
from test_recorte_3d_escadas_fluidez_b import _laje_com_cubetas


def _area_da_peca(planos: np.ndarray) -> float:
    """Área em planta do triângulo dado pelos três planos laterais (interseção dois a dois)."""
    lados = planos[2:, [0, 1, 3]]
    pts = []
    for k in range(3):
        a, b = lados[k], lados[(k + 1) % 3]
        m = np.array([[a[0], a[1]], [b[0], b[1]]])
        pts.append(np.linalg.solve(m, [-a[2], -b[2]]))
    (x0, y0), (x1, y1), (x2, y2) = pts
    return abs((x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)) / 2


def test_pecas_cobrem_a_planta_da_laje():
    contorno, furos = _laje_com_cubetas(6, 6)
    # à mão: L de 4,8 × 4,8 sem o canto 1,92 × 1,92 = 23,04 − 3,6864 = 19,3536 m²; cubetas fora do canto:
    # 36 − as que caem no canto (x0 + 0,6 > 2,88 e y0 + 0,6 > 2,83: i e j em 3, 4, 5 → 9) = 27 × 0,36 = 9,72 m²
    assert len(furos) == 27
    alvo = 19.3536 - 9.72
    a = recorte_malha._anel(contorno, True)
    fs = [recorte_malha._anel(f, False) for f in furos]
    pecas = recorte_malha._pecas_do_prisma(a, fs, 2.88, 3.0)
    assert all(p.shape == (5, 4) for p in pecas)
    for p in pecas:
        assert p[0].tolist() == [0.0, 0.0, -1.0, 2.88] and p[1].tolist() == [0.0, 0.0, 1.0, -3.0]
        assert np.allclose(np.hypot(p[2:, 0], p[2:, 1]), 1.0, rtol=0, atol=1e-15) and not p[2:, 2].any()
    assert abs(sum(_area_da_peca(p) for p in pecas) - alvo) < 1e-9
    # cada peça é convexa e o lado de dentro é o do centroide
    for p in pecas:
        lados = p[2:]
        pts = []
        for k in range(3):
            m = np.array([lados[k, :2], lados[(k + 1) % 3, :2]])
            pts.append(np.linalg.solve(m, [-lados[k, 3], -lados[(k + 1) % 3, 3]]))
        cx, cy = np.mean(pts, axis=0)
        assert (lados[:, 0] * cx + lados[:, 1] * cy + lados[:, 3] < 0).all()


def test_triangulacao_da_tela_guardada_pelos_bits():
    contorno, furos = _laje_com_cubetas(10, 10)
    a = recorte_malha._anel(contorno, True)
    fs = [recorte_malha._anel(f, False) for f in furos]
    assert len(a) + sum(map(len, fs)) >= triangulacao._GUARDAR_A_PARTIR
    triangulacao._GUARDADAS_TELA.clear()
    p1, t1 = triangulacao.triangular_tela(a, fs)
    assert len(triangulacao._GUARDADAS_TELA) == 1
    p2, t2 = triangulacao.triangular_tela(a, fs)
    assert (p1, t1) == (p2, t2) and t1 is not t2          # listas novas: quem recebe pode mexer
    triangulacao._GUARDADAS_TELA.clear()
    assert triangulacao.triangular_tela(a, fs) == (p1, t1)
