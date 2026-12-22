"""Sensibilidade do cortante da viga entre o pilar girado e a primeira linha da laje (VI.11d2s, D-2566).

Modelo mínimo de grelha (w, θx, θy) da V5 no P8 da Cobertura do EST-OP-TRANS-5: o nó central preso; o toco da viga (0,188 m)
e a linha da laje presa ao centro por RIGID (aba de 0,038 m, com dois trechos plastificados) chegam ao mesmo nó. Formam um
anel muito rígido, e a repartição entre os dois depende do momento Mx no nó. Rigidezes e geometria do FOR0006MSE.GRE.

Uso: python tools/bench/anel_no_apoio_girado.py [Fz My] [Mx ...]     (tf e tf·m; padrão: as cargas do TQS, caso VTN)
"""
from __future__ import annotations

import sys

import numpy as np

E, G = 2.952e6, 1.23e6                                   # tf/m², CONCR do .GRE
J_LAJE = 2.8774e-4 / 6                                   # m⁴, 35 × 15 com o redutor de torção 6
NOS = ((12.0, 6.0), (12.06213, 6.0), (12.25, 6.0), (12.25, 5.96213), (12.25, 5.97213), (12.25, 5.99))
RIGID = (2.952e7 / 12, 1.23e7 * 0.1406)
PLAST = (E * 7.383e-7, G * J_LAJE)
BARRAS = ((0, 1, *RIGID), (1, 2, E * 1.245e-3, G * 8e-6), (0, 3, *RIGID), (3, 4, *PLAST),
          (4, 5, E * 2.953e-5, G * J_LAJE), (5, 2, *PLAST))


def _barra(p, q, ei, gj):
    d = np.subtract(q, p)
    comp = float(np.hypot(*d))
    c, s = d / comp
    k = np.zeros((6, 6))
    f = [0, 2, 3, 5]
    k[np.ix_(f, f)] = ei / comp**3 * np.array(
        [[12, 6 * comp, -12, 6 * comp], [6 * comp, 4 * comp**2, -6 * comp, 2 * comp**2],
         [-12, -6 * comp, 12, -6 * comp], [6 * comp, 2 * comp**2, -6 * comp, 4 * comp**2]])
    k[1, 1] = k[4, 4] = gj / comp
    k[1, 4] = k[4, 1] = -gj / comp
    t = np.kron(np.eye(2), np.array([[1, 0, 0], [0, c, s], [0, s, -c]]))
    return t, k


def cortantes(fz: float, my: float, mx: float) -> tuple[float, float]:
    """(cortante no toco da viga, cortante na linha da laje), tf, com Fz, My e Mx no nó da viga em x = 12,25."""
    rig, barras = np.zeros((18, 18)), []
    for i, j, ei, gj in BARRAS:
        t, k = _barra(NOS[i], NOS[j], ei, gj)
        g = [3 * i, 3 * i + 1, 3 * i + 2, 3 * j, 3 * j + 1, 3 * j + 2]
        rig[np.ix_(g, g)] += t.T @ k @ t
        barras.append((g, k @ t))
    carga = np.zeros(18)
    carga[6:9] = fz, mx, my
    u = np.zeros(18)
    u[3:] = np.linalg.solve(rig[3:, 3:], carga[3:])
    return tuple(float((kt @ u[g])[0]) for g, kt in (barras[1], barras[2]))


def main(argv: list[str]) -> None:
    v = [float(a) for a in argv]
    fz, my = (v[0], v[1]) if len(v) >= 2 else (-5.236, 6.161)
    for mx in v[2:] or (-0.03, 0.0, 0.01, 0.02, 0.03):
        toco, linha = cortantes(fz, my, mx)
        print(f"Mx = {mx:+.3f} tf·m   toco da viga {toco:+.3f} tf   linha da laje {linha:+.3f} tf")


if __name__ == "__main__":
    main(sys.argv[1:])
