"""MET.24: a casca elastoplástica com grandes deslocamentos, pela formulação corrotacional. Sem Qt; numpy.

Cada elemento anda e gira com o seu triedro; o que sobra depois de tirar esse movimento de corpo rígido é pequeno e vai para a casca de
`plasticidade` (Crisfield, *Non-linear Finite Element Analysis of Solids and Structures*, v. 2, 1997, cap. 18). Deformações pequenas,
rotações quaisquer. Os giros dos nós são vetores de rotação. A tangente é a do elemento girada mais a rigidez geométrica das forças de
membrana: aproximada, só pesa no número de iterações; o equilíbrio é o exato da posição deformada.
"""
from __future__ import annotations

import numpy as np

from estructo.mef import cascas_lote as cl
from estructo.mef import plasticidade as pl


def rotacao(w: np.ndarray) -> np.ndarray:
    """Matrizes (..., 3, 3) dos vetores de rotação (..., 3): fórmula de Rodrigues."""
    a = np.linalg.norm(w, axis=-1)
    p = a < 1e-6
    s = np.where(p, 1 - a * a / 6, np.sin(a) / np.where(p, 1.0, a))
    c = np.where(p, 0.5 - a * a / 24, (1 - np.cos(a)) / np.where(p, 1.0, a * a))
    x, y, z = np.moveaxis(w, -1, 0)
    o = np.zeros_like(x)
    W = np.stack([o, -z, y, z, o, -x, -y, x, o], axis=-1).reshape(*w.shape[:-1], 3, 3)
    return np.eye(3) + s[..., None, None] * W + c[..., None, None] * (W @ W)


def vetor(R: np.ndarray) -> np.ndarray:
    """O vetor de rotação de cada matriz, para giros menores que meia volta."""
    v = np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], axis=-1) / 2
    s = np.linalg.norm(v, axis=-1)
    c = (np.trace(R, axis1=-2, axis2=-1) - 1) / 2
    p = s < 1e-6
    return v * np.where(p, 1 + s * s / 6, np.arctan2(s, c) / np.where(p, 1.0, s))[..., None]


def triedros(x: np.ndarray) -> np.ndarray:
    """(m, 3, 3): linhas e1, e2, e3 dos quadriláteros `x` (m, 4, 3), sem preferência entre os dois pares de lados."""
    a = x[:, 1] + x[:, 2] - x[:, 0] - x[:, 3]
    b = x[:, 2] + x[:, 3] - x[:, 0] - x[:, 1]
    a, b = (v / np.linalg.norm(v, axis=1)[:, None] for v in (a, b))
    s, d = a + b, a - b
    s, d = (v / np.linalg.norm(v, axis=1)[:, None] for v in (s, d))
    e1, e2 = (s + d) / np.sqrt(2), (s - d) / np.sqrt(2)
    return np.stack([e1, e2, np.cross(e1, e2)], axis=1)


class CascaCorrotacional(pl.CascaPlastica):
    """`nos` é a geometria de partida, já com a imperfeição; o elemento plano do `lote` é o da geometria perfeita. `inicial` (m, 4) é a
    tensão residual ao longo do eixo 1 em cada ponto de Gauss, constante na espessura (kN/m²)."""

    def __init__(self, lote: cl.Lote, quads: np.ndarray, fy: np.ndarray, h: np.ndarray, nos: np.ndarray,
                 inicial: np.ndarray | None = None) -> None:
        self.quads, self.x0 = quads, nos[quads]
        self.r0 = triedros(self.x0)
        super().__init__(lote, self.r0, quads, fy, h, np.arange(len(quads)))
        self.d0 = self.x0 - self.x0.mean(axis=1, keepdims=True)
        if inicial is not None:
            e = -inicial / lote.e[:, None]
            self.aceito.ep[..., 0] = e[:, :, None]
            self.aceito.ep[..., 1] = -lote.nu[:, None, None] * e[:, :, None]
        self.dn = []
        for ponto in cl.GAUSS:
            jac = lote._jac(*ponto)
            self.dn.append(np.linalg.solve(jac, np.broadcast_to(cl._forma(*ponto)[1], (len(quads), 2, 4))))
        self.dn = np.stack(self.dn, axis=1)                                          # (m, 4, 2, 4)

    def avaliar(self, u: np.ndarray, matriz: bool):
        m = len(self.quads)
        ue = u.reshape(-1, 6)[self.quads]
        x = self.x0 + ue[:, :, :3]
        Q = triedros(x).transpose(0, 2, 1) @ self.r0                                 # leva a posição de partida à atual
        d = np.empty((m, 4, 6))
        d[:, :, :3] = (x - x.mean(axis=1, keepdims=True)) @ Q - self.d0
        d[:, :, 3:] = vetor(Q.transpose(0, 2, 1)[:, None] @ rotacao(ue[:, :, 3:]))
        f, k = self._avaliar(d.reshape(m, 24), matriz)
        f = (f.reshape(m, 8, 3) @ Q.transpose(0, 2, 1)).reshape(m, 24)
        if not matriz:
            return f, None
        T = Q[:, None, None]
        k = (T @ k.reshape(m, 8, 3, 8, 3).transpose(0, 1, 3, 2, 4) @ T.transpose(0, 1, 2, 4, 3))
        n = np.einsum("ml,mgli->mgi", self.p, self.tentativa[2])
        N = np.stack([n[..., 0], n[..., 2], n[..., 2], n[..., 1]], axis=-1).reshape(m, 4, 2, 2)
        kg = ((self.dn.transpose(0, 1, 3, 2) @ N @ self.dn) * self.w[:, :, None, None]).sum(axis=1)
        k[:, ::2, ::2] += kg[..., None, None] * np.eye(3)
        k = k.transpose(0, 1, 3, 2, 4).reshape(m, 24, 24)
        return f, (k + k.transpose(0, 2, 1)) / 2
