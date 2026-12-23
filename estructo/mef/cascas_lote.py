"""MF.2: o elemento de casca do Estructo (`analitico.solver.casca`, ADR-0012) montado em lote. Sem Qt; numpy.

Membrana: a mesma do ADR-0012, termo a termo (bilinear com os modos incompatíveis de Taylor, Beresford e Wilson, 1976, e
rotação no plano por penalidade, Hughes e Brezzi, 1989), com Gauss 2 × 2 e o apoio de Winkler consistente.

Placa: quadrilátero de Kirchhoff-Mindlin discreto DKMQ (Katili, 1993, *A new discrete Kirchhoff-Mindlin element based on
Mindlin-Reissner plate theory and assumed shear strain fields*, parte II, Int. J. Numer. Methods Eng. 36), com as rotações
quadráticas nos lados. Na casca fina a deformação por cortante some e ele é o DKQ de Batoz e Ben Tahar (1982). São as
formulações das cascas «Shell-Thin» e «Shell-Thick» do SAP2000; a MITC4 do ADR-0012 tem o momento constante na direção de
cada curvatura e erra 12 % no engaste onde estas erram 1 % (placa quadrada, 32 divisões). Os cortantes saem do equilíbrio,
Q1 = M1,1 + M12,2, com os momentos já médios nos nós (`cortantes`): o gradiente dos momentos de um elemento só não converge.

As contas são feitas para todos os elementos de uma vez e nos eixos da área inteira: os esforços já saem nos eixos 1 e 2.

Deslocamentos locais por nó: u, v, w, θ1, θ2, θ3. Esforços por metro: n1, n2, n12, m1, m2, m12 (m > 0 traciona a face
+3), q1, q2.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.analitico.solver.casca import CANTOS, FATOR_DRILLING, GAUSS, KAPPA

ESFORCOS = ("n1", "n2", "n12", "m1", "m2", "m12", "q1", "q2")
_MEMBRANA = np.array([6 * n + g for n in range(4) for g in (0, 1, 5)])
_PLACA = np.array([6 * n + g for n in range(4) for g in (2, 3, 4)])
_S = np.array(CANTOS)
# dos pontos de Gauss aos cantos: o campo bilinear que passa pelos quatro pontos, lido em ξ, η = ±1
EXTRAPOLAR = np.array([[(1 + np.sqrt(3.0) * a * p) * (1 + np.sqrt(3.0) * b * q) / 4.0 for p, q in CANTOS]
                       for a, b in CANTOS])


def _serendipidade(xi: float, eta: float) -> np.ndarray:
    """(2, 8): ∂N/∂ξ e ∂N/∂η do quadrilátero de 8 nós, cantos e meios dos lados 12, 23, 34 e 41."""
    a, b = _S[:, 0], _S[:, 1]
    d = np.zeros((2, 8))
    d[0, :4] = a * (1 + eta * b) * (2 * xi * a + eta * b) / 4
    d[1, :4] = b * (1 + xi * a) * (xi * a + 2 * eta * b) / 4
    for k, (p, q) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
        if p == 0:
            d[:, 4 + k] = -xi * (1 + eta * q), (1 - xi ** 2) * q / 2
        else:
            d[:, 4 + k] = (1 - eta ** 2) * p / 2, -eta * (1 + xi * p)
    return d


def _forma(xi: float, eta: float) -> tuple[np.ndarray, np.ndarray]:
    a, b = _S[:, 0], _S[:, 1]
    return (1 + xi * a) * (1 + eta * b) / 4, np.array([a * (1 + eta * b) / 4, b * (1 + xi * a) / 4])


@dataclass
class Lote:
    """`xy` (m, 4, 2) nos eixos da área; e em kN/m², t em m, kv em kN/m³ (um valor por elemento)."""
    xy: np.ndarray
    e: np.ndarray
    nu: np.ndarray
    t: np.ndarray
    kv: np.ndarray
    e_membrana: np.ndarray                        # E e ν da membrana (os do estado plano de deformação, quando é o caso)
    nu_membrana: np.ndarray
    fina: np.ndarray                              # sem a deformação por cortante da placa

    def __post_init__(self) -> None:
        def base(e, nu):
            d = np.zeros((len(e), 3, 3))
            d[:, 0, 0] = d[:, 1, 1] = 1.0
            d[:, 0, 1] = d[:, 1, 0] = nu
            d[:, 2, 2] = (1 - nu) / 2
            return d * (e / (1 - nu ** 2))[:, None, None]

        self.dm = base(self.e_membrana, self.nu_membrana) * self.t[:, None, None]
        self.db = base(self.e, self.nu) * (self.t ** 3 / 12)[:, None, None]
        self.gt = self.e / (2 * (1 + self.nu)) * self.t
        self.gm = self.e_membrana / (2 * (1 + self.nu_membrana)) * self.t
        self.j0 = np.linalg.inv(self._jac(0.0, 0.0))
        self.det0 = np.linalg.det(self._jac(0.0, 0.0))

        self._giros, self._gama = self._lados()

    def _lados(self) -> tuple[np.ndarray, np.ndarray]:
        """Pelos GL de placa (w, θ1, θ2) dos cantos: (m, 2, 8, 12) βx e βy (u = z·βx, v = z·βy; βx = θ2, βy = −θ1) nos 8
        nós e (m, 4, 12) a distorção γ de cada lado. No lado ij, βs = linear + 4·s·(1 − s)·Δ, γ constante, e
        γ = −(2/3)·φ·Δ com φ = 2/(κ·(1 − ν))·(t/L)²: Δ = −3/(2·L·(1 + φ))·[wj − wi + L/2·(βsi + βsj)] (Katili, 1993)."""
        h, gama = np.zeros((len(self.t), 2, 8, 12)), np.zeros((len(self.t), 4, 12))
        for n in range(4):
            h[:, 0, n, 3 * n + 2], h[:, 1, n, 3 * n + 1] = 1.0, -1.0
        for i in range(4):
            j = (i + 1) % 4
            d = self.xy[:, j] - self.xy[:, i]
            L = np.linalg.norm(d, axis=1)
            tg = d / L[:, None]
            fi = np.where(self.fina, 0.0, 2 / (KAPPA * (1 - self.nu)) * (self.t / L) ** 2)
            soma = h[:, :, i] + h[:, :, j]
            delta = np.einsum("md,mdk->mk", tg, soma) * L[:, None] / 2
            delta[:, 3 * j] += 1.0
            delta[:, 3 * i] -= 1.0
            delta *= (-1.5 / (L * (1 + fi)))[:, None]
            h[:, :, 4 + i] = soma / 2 + tg[:, :, None] * delta[:, None, :]
            gama[:, i] = -2 / 3 * fi[:, None] * delta * (L / 2)[:, None] * (1 if i < 2 else -1)    # covariante, em ξ ou η
        return h, gama

    def _jac(self, xi, eta) -> np.ndarray:
        return np.einsum("ij,mjk->mik", _forma(xi, eta)[1], self.xy)

    def _ponto(self, xi, eta):
        """(det, N, Bm 3×12, Bi 3×4, Bd 12, Bb 3×12, Bs 2×12) no ponto, com os GL de membrana (u, v, θ3) e de placa
        (w, θ1, θ2) separados: na casca plana os dois não se acoplam."""
        m = len(self.t)
        n, d = _forma(xi, eta)
        jac = self._jac(xi, eta)
        det = np.linalg.det(jac)
        inv = np.linalg.inv(jac)
        dx = inv @ d
        bm = np.zeros((m, 3, 12))
        bm[:, 0, 0::3], bm[:, 1, 1::3] = dx[:, 0], dx[:, 1]
        bm[:, 2, 0::3], bm[:, 2, 1::3] = dx[:, 1], dx[:, 0]
        d8 = inv @ _serendipidade(xi, eta)
        gx, gy = d8 @ self._giros[:, 0], d8 @ self._giros[:, 1]                 # ∂/∂1 e ∂/∂2 de βx e de βy
        bb = np.stack([gx[:, 0], gy[:, 1], gx[:, 1] + gy[:, 0]], axis=1)
        bd = np.zeros((m, 12))
        bd[:, 2::3] = n
        bd[:, 0::3], bd[:, 1::3] = 0.5 * dx[:, 1], -0.5 * dx[:, 0]
        dp = self.j0 @ np.array([[-2 * xi, 0.0], [0.0, -2 * eta]])
        bi = np.zeros((m, 3, 4))
        bi[:, 0, 0:2], bi[:, 1, 2:4], bi[:, 2, 0:2], bi[:, 2, 2:4] = dp[:, 0], dp[:, 1], dp[:, 1], dp[:, 0]
        bi *= (self.det0 / det)[:, None, None]
        c = self._gama
        bs = inv @ np.stack([(1 - eta) / 2 * c[:, 0] + (1 + eta) / 2 * c[:, 2],
                             (1 - xi) / 2 * c[:, 3] + (1 + xi) / 2 * c[:, 1]], axis=1)
        return det, n, bm, bi, bd, bb, bs

    def rigidez(self) -> np.ndarray:
        """(m, 24, 24) nos eixos da área."""
        m = len(self.t)
        km, kb = np.zeros((m, 12, 12)), np.zeros((m, 12, 12))
        kci, kii = np.zeros((m, 12, 4)), np.zeros((m, 4, 4))
        for xi, eta in GAUSS:
            det, n, bm, bi, bd, bb, bs = self._ponto(xi, eta)
            if det.min() <= 0.0:
                raise ValueError("elemento de área com jacobiano não positivo")
            w = det[:, None, None]
            db = self.dm @ bm * w
            km += bm.transpose(0, 2, 1) @ db
            km += (bd[:, :, None] * bd[:, None, :]) * (FATOR_DRILLING * self.gm * det)[:, None, None]
            kci += db.transpose(0, 2, 1) @ bi
            kii += bi.transpose(0, 2, 1) @ (self.dm @ bi) * w
            kb += bb.transpose(0, 2, 1) @ (self.db @ bb) * w
            kb += bs.transpose(0, 2, 1) @ bs * (KAPPA * self.gt * det)[:, None, None]
            kb[:, 0::3, 0::3] += np.outer(n, n) * (self.kv * det)[:, None, None]
        self._alfa = -np.linalg.solve(kii, kci.transpose(0, 2, 1))              # modos incompatíveis condensados
        km += kci @ self._alfa
        k = np.zeros((m, 24, 24))
        k[:, _MEMBRANA[:, None], _MEMBRANA] = km
        k[:, _PLACA[:, None], _PLACA] = kb
        return k

    def pesos(self) -> np.ndarray:
        """(m, 4): ∫N dA de cada nó, a carga consistente de 1 kN/m²."""
        return sum(_forma(xi, eta)[0][None, :] * np.linalg.det(self._jac(xi, eta))[:, None] for xi, eta in GAUSS)

    def esforcos(self, ul: np.ndarray) -> np.ndarray:
        """Esforços (m, 4 pontos de Gauss, 6, casos), sem os cortantes, para os deslocamentos locais `ul` (m, 24, casos)."""
        um, ub = ul[:, _MEMBRANA], ul[:, _PLACA]
        alfa = self._alfa @ um
        saida = np.empty((len(self.t), 4, 6, ul.shape[2]))
        for g, (xi, eta) in enumerate(GAUSS):
            _det, _n, bm, bi, _bd, bb, _bs = self._ponto(xi, eta)
            saida[:, g, 0:3] = self.dm @ (bm @ um + bi @ alfa)
            saida[:, g, 3:6] = self.db @ (bb @ ub)
        return saida

    def cortantes(self, momentos: np.ndarray) -> np.ndarray:
        """(m, 4 cantos, 2, casos): Q1 e Q2 dos momentos nos cantos (m, 4, 3, casos), pelo equilíbrio da placa."""
        saida = np.empty((len(self.t), 4, 2, momentos.shape[3]))
        for n, (xi, eta) in enumerate(CANTOS):
            dm = np.einsum("mdn,mnec->mdec", np.linalg.inv(self._jac(xi, eta)) @ _forma(xi, eta)[1], momentos)
            saida[:, n, 0], saida[:, n, 1] = dm[:, 0, 0] + dm[:, 1, 2], dm[:, 1, 1] + dm[:, 0, 2]
        return saida
