"""MF.2/MF.7: o elemento de casca da calculadora, em lote. Sem Qt; numpy.

É a casca do SAP2000: as matrizes de rigidez, as tensões e os esforços de um elemento conferem com os do SAP2000 v24 até a
12ª casa, em quadrado, retângulo, losango e quadrilátero qualquer (`tests/dados/sap2000_elemento.json`, tirado pela API com
`tools/bench/sap2000_elemento.py`). A placa espessa é a exceção (D-2651).

Membrana com rotação no plano (Wilson, *Three-Dimensional Static and Dynamic Analysis of Structures*, 3ª ed., cap. 9;
Ibrahimbegovic, Taylor e Wilson, 1990): bilinear, com o deslocamento normal quadrático de cada lado preso às rotações dos
cantos, L/8·(θj − θi), a deformação média dele retirada (ensaio da malha), e a bolha (1 − ξ²)·(1 − η²) condensada. Gauss
2 × 2. A rotação do centro menos a média das rotações tem rigidez 0,4·G; a rotação alternada dos cantos, 5·10⁻⁵·G. As
tensões são as da parte sem a bolha, nos pontos de Gauss, levadas aos nós.

Placa: quadrilátero de Kirchhoff-Mindlin discreto DKMQ (Katili, 1993, *A new discrete Kirchhoff-Mindlin element based on
Mindlin-Reissner plate theory and assumed shear strain fields*, parte II, Int. J. Numer. Methods Eng. 36), com as rotações
quadráticas nos lados. Na casca fina a deformação por cortante some e ele é o DKQ de Batoz e Ben Tahar (1982), o
«Shell-Thin» do SAP2000. Os cortantes saem do equilíbrio dos momentos do elemento, Q1 = −(M1,1 + M12,2), nos pontos de
Gauss, levados aos nós.

As contas são feitas para todos os elementos de uma vez e nos eixos da área inteira: os esforços já saem nos eixos 1 e 2.

Deslocamentos locais por nó: u, v, w, θ1, θ2, θ3. Esforços por metro, com os sinais do SAP2000: n1, n2, n12, m1, m2, m12
(m > 0 traciona a face −3, a de baixo numa laje), q1, q2.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.analitico.solver.casca import CANTOS, GAUSS, KAPPA

DRILLING, DRILLING_ALTERNADA = 0.4, 5.0e-5         # × G, os do SAP2000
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
        self._giros, self._gama = self._lados()
        # das rotações dos cantos aos deslocamentos normais (u, v) do meio dos lados, L/8·(θi − θj)·(normal para fora)
        self._normal = np.zeros((len(self.t), 2, 4, 4))
        for i in range(4):
            j = (i + 1) % 4
            d = self.xy[:, j] - self.xy[:, i]
            for n, s in ((j, 0.125), (i, -0.125)):
                self._normal[:, 0, i, n], self._normal[:, 1, i, n] = s * d[:, 1], -s * d[:, 0]
        self._media = np.zeros((len(self.t), 3, 4))
        area = 0.0
        for g in GAUSS:
            det, dq = np.linalg.det(self._jac(*g)), self._meios(*g)
            self._media += dq * det[:, None, None]
            area = area + det
        self.area = area
        self._media /= area[:, None, None]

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

    def _meios(self, xi, eta) -> np.ndarray:
        """(m, 3, 4): deformações da membrana dos deslocamentos dos meios dos lados, pelas rotações dos cantos."""
        d = np.linalg.inv(self._jac(xi, eta)) @ _serendipidade(xi, eta)[:, 4:]
        gu, gv = d @ self._normal[:, 0], d @ self._normal[:, 1]
        return np.stack([gu[:, 0], gv[:, 1], gu[:, 1] + gv[:, 0]], axis=1)

    def _jac(self, xi, eta) -> np.ndarray:
        return np.einsum("ij,mjk->mik", _forma(xi, eta)[1], self.xy)

    def _ponto(self, xi, eta):
        """(det, N, Bm 3×12, Bi 3×2, Bb 3×12, Bs 2×12) no ponto, com os GL de membrana (u, v, θ3) e de placa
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
        bm[:, :, 2::3] = self._meios(xi, eta) - self._media
        d8 = inv @ _serendipidade(xi, eta)
        gx, gy = d8 @ self._giros[:, 0], d8 @ self._giros[:, 1]                 # ∂/∂1 e ∂/∂2 de βx e de βy
        bb = np.stack([gx[:, 0], gy[:, 1], gx[:, 1] + gy[:, 0]], axis=1)
        bolha = inv @ np.array([-2 * xi * (1 - eta ** 2), -2 * eta * (1 - xi ** 2)])
        bi = np.zeros((m, 3, 2))
        bi[:, 0, 0], bi[:, 1, 1], bi[:, 2, 0], bi[:, 2, 1] = bolha[:, 0], bolha[:, 1], bolha[:, 1], bolha[:, 0]
        c = self._gama
        bs = inv @ np.stack([(1 - eta) / 2 * c[:, 0] + (1 + eta) / 2 * c[:, 2],
                             (1 - xi) / 2 * c[:, 3] + (1 + xi) / 2 * c[:, 1]], axis=1)
        return det, n, bm, bi, bb, bs

    def rigidez(self) -> np.ndarray:
        """(m, 24, 24) nos eixos da área."""
        m = len(self.t)
        km, kb = np.zeros((m, 12, 12)), np.zeros((m, 12, 12))
        kci, kii = np.zeros((m, 12, 2)), np.zeros((m, 2, 2))
        for xi, eta in GAUSS:
            det, n, bm, bi, bb, bs = self._ponto(xi, eta)
            if det.min() <= 0.0:
                raise ValueError("elemento de área com jacobiano não positivo")
            w = det[:, None, None]
            db = self.dm @ bm * w
            km += bm.transpose(0, 2, 1) @ db
            kci += db.transpose(0, 2, 1) @ bi
            kii += bi.transpose(0, 2, 1) @ (self.dm @ bi) * w
            kb += bb.transpose(0, 2, 1) @ (self.db @ bb) * w
            kb += bs.transpose(0, 2, 1) @ bs * (KAPPA * self.gt * det)[:, None, None]
            kb[:, 0::3, 0::3] += np.outer(n, n) * (self.kv * det)[:, None, None]
        km -= kci @ np.linalg.solve(kii, kci.transpose(0, 2, 1))                # a bolha condensada
        dx = np.linalg.inv(self._jac(0.0, 0.0)) @ _forma(0.0, 0.0)[1]
        giro, alternada = np.zeros((m, 12)), np.zeros(12)
        giro[:, 0::3], giro[:, 1::3], giro[:, 2::3] = -dx[:, 1] / 2, dx[:, 0] / 2, -0.25
        d = np.linalg.inv(self._jac(0.0, 0.0)) @ _serendipidade(0.0, 0.0)[:, 4:]            # e o giro dos meios dos lados
        giro[:, 2::3] += ((d @ self._normal[:, 1])[:, 0] - (d @ self._normal[:, 0])[:, 1]) / 2
        alternada[2::3] = 1.0, -1.0, 1.0, -1.0
        km += (giro[:, :, None] * giro[:, None, :]) * (DRILLING * self.gm * self.area)[:, None, None]
        km += np.outer(alternada, alternada) * (DRILLING_ALTERNADA * self.gm * self.area)[:, None, None]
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
        saida = np.empty((len(self.t), 4, 6, ul.shape[2]))
        for g, (xi, eta) in enumerate(GAUSS):
            _det, _n, bm, _bi, bb, _bs = self._ponto(xi, eta)
            saida[:, g, 0:3] = self.dm @ (bm @ um)
            saida[:, g, 3:6] = -self.db @ (bb @ ub)
        return saida

    def cortantes(self, momentos: np.ndarray) -> np.ndarray:
        """(m, 4 pontos de Gauss, 2, casos): Q1 e Q2 dos momentos do elemento nos cantos (m, 4, 3, casos), pelo
        equilíbrio da placa."""
        saida = np.empty((len(self.t), 4, 2, momentos.shape[3]))
        for n, (xi, eta) in enumerate(GAUSS):
            dm = np.einsum("mdn,mnec->mdec", np.linalg.inv(self._jac(xi, eta)) @ _forma(xi, eta)[1], momentos)
            saida[:, n, 0], saida[:, n, 1] = -(dm[:, 0, 0] + dm[:, 1, 2]), -(dm[:, 1, 1] + dm[:, 0, 2])
        return saida
