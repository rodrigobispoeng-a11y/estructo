"""MF.9e: elemento sólido de oito nós em lote. Sem Qt; numpy.

Hexaedro trilinear com nove modos de deformação incompatíveis (Wilson et al., 1973; Cook, Malkus, Plesha e Witt, *Concepts and
Applications of Finite Element Analysis*, 4.ª ed., 6.6), condensados no elemento, e 2 × 2 × 2 pontos de Gauss. Com eles, um só elemento
na altura já flete sem travar. A deformação dos modos incompatíveis perde a sua média no volume (Wilson e Ibrahimbegovic, *Finite
Elements in Analysis and Design*, 7, 1990), o que faz o elemento passar no teste do remendo com qualquer forma: é o sólido do SAP2000,
igual a ele em qualquer forma (MF.10, `test_hexaedro_igual_ao_do_sap2000`).

Ordem dos nós: os quatro da base, anti-horários vistos de cima, e os quatro do topo. Tensões globais na ordem `TENSOES`.
"""
from __future__ import annotations

from functools import cached_property

import numpy as np

TENSOES = ("sx", "sy", "sz", "txy", "tyz", "tzx")
_C = np.array([(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], float)
GAUSS = _C / np.sqrt(3.0)                       # na ordem dos nós


def _forma(p) -> tuple[np.ndarray, np.ndarray]:
    f = 1 + _C * p
    return f.prod(axis=1) / 8, np.array([_C[:, k] * f[:, (k + 1) % 3] * f[:, (k + 2) % 3] / 8 for k in range(3)])


# valor nos nós a partir dos pontos de Gauss (extrapolação trilinear)
EXTRAPOLAR = np.array([_forma(c * np.sqrt(3.0))[0] for c in _C])


def _b(d: np.ndarray) -> np.ndarray:
    """(m, 6, 3·k) das derivadas globais (m, 3, k)."""
    m, _, k = d.shape
    b = np.zeros((m, 6, 3 * k))
    x, y, z = d[:, 0], d[:, 1], d[:, 2]
    b[:, 0, 0::3], b[:, 1, 1::3], b[:, 2, 2::3] = x, y, z
    b[:, 3, 0::3], b[:, 3, 1::3] = y, x
    b[:, 4, 1::3], b[:, 4, 2::3] = z, y
    b[:, 5, 2::3], b[:, 5, 0::3] = x, z
    return b


class LoteSolidos:
    """`xyz` (m, 8, 3), E em kN/m²."""

    def __init__(self, xyz: np.ndarray, e: np.ndarray, nu: np.ndarray) -> None:
        self.xyz, self.e, self.nu = xyz, e, nu
        self.det = np.stack([np.linalg.det(_forma(p)[1] @ xyz) for p in GAUSS], axis=1)               # (m, 8)

    @cached_property
    def d(self) -> np.ndarray:
        c = self.e / ((1 + self.nu) * (1 - 2 * self.nu))
        d = np.zeros((len(c), 6, 6))
        d[:, :3, :3] = (c * self.nu)[:, None, None]
        d[:, range(3), range(3)] = (c * (1 - self.nu))[:, None]
        d[:, range(3, 6), range(3, 6)] = (c * (1 - 2 * self.nu) / 2)[:, None]
        return d

    def derivadas(self, g: int) -> np.ndarray:
        """∂N/∂x, ∂N/∂y, ∂N/∂z (m, 3, 8) no ponto de Gauss."""
        d = _forma(GAUSS[g])[1]
        return np.linalg.solve(d @ self.xyz, np.broadcast_to(d, (len(self.xyz), 3, 8)))

    def derivadas_no_centro(self) -> np.ndarray:
        d = _forma(np.zeros(3))[1]
        return np.linalg.solve(d @ self.xyz, np.broadcast_to(d, (len(self.xyz), 3, 8)))

    @cached_property
    def _incompativeis(self) -> np.ndarray:
        """(8 pontos de Gauss, m, 6, 9): B dos modos incompatíveis, menos a média no volume do elemento."""
        b = []
        for p in GAUSS:
            di = np.broadcast_to(np.diag(-2 * p), (len(self.xyz), 3, 3))
            b.append(_b(np.linalg.solve(_forma(p)[1] @ self.xyz, di)))
        b = np.array(b)
        return b - np.einsum("mg,gmij->mij", self.det / self.det.sum(axis=1, keepdims=True), b)

    def _bs(self, g: int) -> tuple[np.ndarray, np.ndarray]:
        """B dos nós (m, 6, 24) e dos modos incompatíveis (m, 6, 9)."""
        return _b(self.derivadas(g)), self._incompativeis[g]

    @cached_property
    def _matrizes(self) -> tuple[np.ndarray, np.ndarray]:
        """(rigidez condensada, α = A·u dos modos incompatíveis)."""
        m = len(self.xyz)
        kuu, kau, kaa = np.zeros((m, 24, 24)), np.zeros((m, 9, 24)), np.zeros((m, 9, 9))
        for g in range(8):
            b, bi = self._bs(g)
            w = self.det[:, g, None, None]
            db = self.d @ b * w
            kuu += b.transpose(0, 2, 1) @ db
            kau += bi.transpose(0, 2, 1) @ db
            kaa += bi.transpose(0, 2, 1) @ (self.d @ bi) * w
        a = -np.linalg.solve(kaa, kau)
        return kuu + kau.transpose(0, 2, 1) @ a, a

    def rigidez(self) -> np.ndarray:
        return self._matrizes[0]

    def pesos(self) -> np.ndarray:
        """∫N dV em cada nó (m, 8)."""
        return self.det @ np.array([_forma(p)[0] for p in GAUSS])

    def tensoes(self, u: np.ndarray) -> np.ndarray:
        """(m, 8 pontos de Gauss, 6, casos) dos deslocamentos (m, 24, casos)."""
        a = self._matrizes[1] @ u
        s = []
        for g in range(8):
            b, bi = self._bs(g)
            s.append(self.d @ (b @ u + bi @ a))
        return np.stack(s, axis=1)

    def geometrica(self, s: np.ndarray) -> np.ndarray:
        """∫ ∇Nᵀ·[σ]·∇N dV (m, 8, 8), igual nas três translações, com σ (m, 8, 6)."""
        k = np.zeros((len(s), 8, 8))
        for g in range(8):
            d = self.derivadas(g)
            sx, sy, sz, txy, tyz, tzx = s[:, g].T
            t = np.array([[sx, txy, tzx], [txy, sy, tyz], [tzx, tyz, sz]]).transpose(2, 0, 1)
            k += d.transpose(0, 2, 1) @ t @ d * self.det[:, g, None, None]
        return k
