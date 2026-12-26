"""MF.2: barra de pórtico espacial com deformação por cortante, em lote. Sem Qt; numpy.

Rigidez de Timoshenko (Przemieniecki, *Theory of Matrix Structural Analysis*, 1968, cap. 5; McGuire, Gallagher e Ziemian,
*Matrix Structural Analysis*, 2.ª ed., 4.5): em cada plano de flexão, com Φ = 12·E·I/(G·Av·L²), os termos 12·E·I/L³,
6·E·I/L², 4·E·I/L e 2·E·I/L viram 12/(1 + Φ), 6/(1 + Φ), (4 + Φ)/(1 + Φ) e (2 − Φ)/(1 + Φ). As forças de engastamento da
carga uniforme não mudam (simetria); as da carga linear saem da rigidez vezes as rotações da viga biapoiada, que não
dependem do cortante (∫V dx = 0).
Com Av infinita é a barra do solver do Estructo (`nucleo.rigidez_local`), e
`test_mef_analise` confere isso.

Ordem local: ux, uy, uz, θx, θy, θz na ponta i e na j; x ao longo da barra, z local «para cima» (`v_ref`), y = z × x.
"""
from __future__ import annotations

import copy

import numpy as np

_XY = np.array([1, 5, 7, 11])
_XZ = np.array([2, 4, 8, 10])


class LoteBarras:
    """`g` é um dicionário de vetores (n,): e, g (kN/m²), a, ay, az (áreas de cortante, m²; 0 = sem a deformação),
    iy, iz, j (m⁴). `solto` (n, 12): GL locais liberados nas pontas."""

    def __init__(self, xi: np.ndarray, xj: np.ndarray, g: dict[str, np.ndarray], solto: np.ndarray) -> None:
        d = xj - xi
        self.L = L = np.linalg.norm(d, axis=1)
        n = len(L)
        ex = d / L[:, None]
        vertical = np.hypot(ex[:, 0], ex[:, 1]) < 1e-6
        ref = np.where(vertical[:, None], (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
        ez = ref - np.einsum("ni,ni->n", ref, ex)[:, None] * ex
        ez /= np.linalg.norm(ez, axis=1)[:, None]
        self.r = np.stack([ex, np.cross(ez, ex), ez], axis=1)
        k = np.zeros((n, 12, 12))
        for p, s in ((0, g["e"] * g["a"] / L), (3, g["g"] * g["j"] / L)):
            k[:, p, p] = k[:, p + 6, p + 6] = s
            k[:, p, p + 6] = k[:, p + 6, p] = -s
        self.fi = []                                          # Φ em xy e em xz
        for ix, i, av, sinal in ((_XY, g["iz"], g["ay"], 1.0), (_XZ, g["iy"], g["az"], -1.0)):
            ei = g["e"] * i
            with np.errstate(divide="ignore"):
                fi = np.where(av > 0, 12 * ei / (g["g"] * np.where(av > 0, av, 1.0) * L ** 2), 0.0)
            self.fi.append(fi)
            c = ei / (L * (1 + fi))
            a, b, p, q = 12 * c / L ** 2, 6 * c / L * sinal, (4 + fi) * c, (2 - fi) * c
            m = np.array([[a, b, -a, b], [b, p, -b, q], [-a, -b, a, -b], [b, q, -b, p]]).transpose(2, 0, 1)
            k[:, ix[:, None], ix] = m
        self.solto = solto
        self._condensar(k)

    def _condensar(self, k: np.ndarray) -> None:
        self.k, solto = k, self.solto
        # liberações condensadas: S leva os GL do nó aos da barra, com os liberados valendo o que anula a força neles
        self.com = np.flatnonzero(solto.any(axis=1))
        ks, s = k[self.com], solto[self.com].astype(float)
        kcc = ks * s[:, :, None] * s[:, None, :] + np.eye(12) * (1 - s)[:, :, None]
        self.inv = np.linalg.inv(kcc) * s[:, :, None] * s[:, None, :]
        self.kc = k.copy()
        self.kc[self.com] = ks - ks @ self.inv @ ks
        self.kc[self.com] *= (1 - s)[:, :, None] * (1 - s)[:, None, :]

    def com_normal(self, n: np.ndarray) -> "LoteBarras":
        """As mesmas barras com a rigidez geométrica da força normal `n` (tração positiva), a matriz consistente de
        `nucleo.rigidez_geometrica`."""
        L = self.L
        s = n / L
        kg = np.zeros_like(self.k)
        for ix, sinal in ((_XY, 1.0), (_XZ, -1.0)):
            a, b, p, q = 1.2 * s, sinal * n / 10, 2 * n * L / 15, -n * L / 30
            kg[:, ix[:, None], ix] = np.array([[a, b, -a, b], [b, p, -b, q], [-a, -b, a, -b], [b, q, -b, p]]).transpose(2, 0, 1)
        novo = copy.copy(self)
        novo._condensar(self.k + kg)
        return novo

    def engastamento(self, q: np.ndarray, dq: np.ndarray | None = None) -> np.ndarray:
        """Forças nodais equivalentes (n, 12, casos), locais e já com as liberações, da carga local que vai de `q` na
        ponta i a `q + dq` na ponta j (n, 3, casos)."""
        f = self._engastamento(q, dq)
        f[self.com] -= self.k[self.com] @ (self.inv @ f[self.com])
        f[self.com] *= ~self.solto[self.com][:, :, None]
        return f

    def _engastamento(self, q: np.ndarray, dq: np.ndarray | None = None) -> np.ndarray:
        L = self.L[:, None]
        f = np.zeros((len(self.L), 12, q.shape[2]))
        for g in range(3):
            f[:, g] = f[:, 6 + g] = q[:, g] * L / 2
        f[:, 4], f[:, 10] = -q[:, 2] * L ** 2 / 12, q[:, 2] * L ** 2 / 12
        f[:, 5], f[:, 11] = q[:, 1] * L ** 2 / 12, -q[:, 1] * L ** 2 / 12
        if dq is not None:                                    # parcela triangular, de 0 a dq
            f[:, 0] += dq[:, 0] * L / 6
            f[:, 6] += dq[:, 0] * L / 3
            for g, m, sinal, fi in ((1, 5, 1.0, self.fi[0][:, None]), (2, 4, -1.0, self.fi[1][:, None])):
                w = dq[:, g] * L
                f[:, g] += w * (1 / 6 - 1 / (60 * (1 + fi)))
                f[:, 6 + g] += w * (1 / 3 + 1 / (60 * (1 + fi)))
                f[:, m] += sinal * w * L * (12 + 15 * fi) / (360 * (1 + fi))
                f[:, 6 + m] -= sinal * w * L * (18 + 15 * fi) / (360 * (1 + fi))
        return f

    def forcas(self, ul: np.ndarray, q: np.ndarray, dq: np.ndarray | None = None) -> np.ndarray:
        """Forças locais nas pontas (n, 12, casos) dos deslocamentos locais dos nós."""
        f = self._engastamento(q, dq)
        ul = ul.copy()
        c, s = self.com, self.solto[self.com][:, :, None]
        presos = np.where(s, 0.0, ul[c])
        ul[c] = presos + self.inv @ (f[c] - self.k[c] @ presos)
        return self.k @ ul - f
