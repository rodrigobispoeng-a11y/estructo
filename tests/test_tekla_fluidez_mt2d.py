"""MT.2d: o envio ao Tekla lê as peças de aço uma vez e acha as placas em bloco, com o mesmo resultado."""
from __future__ import annotations

import numpy as np

from estructo.tekla import malhas


def _faces_uma_a_uma(v, t):
    """A conta de antes: cada triângulo contra cada plano."""
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    area = np.linalg.norm(n, axis=1)
    n, planos = n / area[:, None], []
    d = np.einsum("ij,ij->i", n, v[t[:, 0]])
    for k in np.argsort(-area):
        igual = next((q for q in planos if q[0] @ n[k] > 1 - 1e-8 and abs(q[1] - d[k]) < malhas.TOL), None)
        if igual is None:
            planos.append([n[k], d[k], area[k]])
        else:
            igual[2] += area[k]
    planos.sort(key=lambda q: -q[2])
    return [(tuple(q[0].tolist()), float(q[1])) for q in planos]


def _prisma(lados: int, raio: float, altura: float):
    ang = 2 * np.pi * np.arange(lados) / lados
    base = np.column_stack([raio * np.cos(ang), raio * np.sin(ang)])
    v = np.vstack([np.column_stack([base, np.full(lados, z)]) for z in (0.0, altura)])
    t = [(0, k + 1, k) for k in range(1, lados - 1)] + [(lados, lados + k, lados + k + 1) for k in range(1, lados - 1)]
    for k in range(lados):
        j = (k + 1) % lados
        t += [(k, j, lados + j), (k, lados + j, lados + k)]
    return v, np.array(t)


def test_os_planos_das_faces_sao_os_mesmos():
    for lados in (3, 4, 6, 24):
        v, t = _prisma(lados, 0.02, 0.10)
        giro = np.linalg.qr(np.array([[1.0, 0.2, 0.1], [0.0, 1.0, 0.3], [0.2, 0.0, 1.0]]))[0]
        for w in (v, v @ giro.T + (12.0, 7.0, 3.0)):
            feitas = [(tuple(n.tolist()), d) for n, d in malhas._faces(w, t)]  # noqa: SLF001
            assert feitas == _faces_uma_a_uma(w, t) and len(feitas) == lados + 2


def test_o_parafuso_sextavado_vira_uma_placa():
    v, t = _prisma(6, 0.02, 0.10)
    placa, = malhas.como_placa(v, t)
    assert len(placa.contorno) == 6 and abs(placa.espessura - 0.10) < 1e-9 and not placa.furos and not placa.planos
