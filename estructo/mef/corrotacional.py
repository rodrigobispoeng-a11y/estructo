"""MET.24: a casca elastoplástica com grandes deslocamentos, pela formulação corrotacional. Sem Qt; numpy.

Cada elemento anda e gira com o seu triedro; o que sobra depois de tirar esse movimento de corpo rígido é pequeno e vai para a casca de
`plasticidade` (Crisfield, *Non-linear Finite Element Analysis of Solids and Structures*, v. 2, 1997, cap. 18). Deformações pequenas,
rotações quaisquer. Os giros dos nós são vetores de rotação, e o acréscimo deles gira a posição de agora (`compor`). A tangente é a do elemento girada
mais o que o giro do triedro muda nos deslocamentos locais e na direção das forças, feita simétrica: a diferença some no equilíbrio.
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


def compor(w: np.ndarray, giro: np.ndarray) -> np.ndarray:
    """O vetor de rotação de quem já girou `w` e gira mais `giro` em torno dos eixos globais."""
    return vetor(rotacao(giro) @ rotacao(w))


def antissimetrica(v: np.ndarray) -> np.ndarray:
    """(..., 3, 3): a matriz de v × ( )."""
    x, y, z = np.moveaxis(v, -1, 0)
    o = np.zeros_like(x)
    return np.stack([o, -z, y, z, o, -x, -y, x, o], axis=-1).reshape(*v.shape[:-1], 3, 3)


def _diagonais(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(m, 3): as duas direções médias dos quadriláteros."""
    return x[:, 1] + x[:, 2] - x[:, 0] - x[:, 3], x[:, 2] + x[:, 3] - x[:, 0] - x[:, 1]


def giro_do_triedro(x: np.ndarray, r: np.ndarray) -> np.ndarray:
    """(m, 3, 12): o giro de `triedros(x)`, que são `r`, por deslocamento dos quatro nós."""
    a, b = _diagonais(x)
    la, lb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)
    a, b, normal = a / la[:, None], b / lb[:, None], r[:, 2]
    # as duas direções seguem no plano: n·δa = −δn·a, e o giro no plano é a média dos giros delas
    plano = np.cross(a, b)
    det = (plano * normal).sum(axis=1)
    da = (np.cross(normal, a)[:, None] * normal[:, :, None] / 2 + b[:, :, None] * -normal[:, None] / det[:, None, None]) / la[:, None, None]
    db = (np.cross(normal, b)[:, None] * normal[:, :, None] / 2 + a[:, :, None] * normal[:, None] / det[:, None, None]) / lb[:, None, None]
    return np.concatenate([-da - db, da - db, da + db, db - da], axis=2)


def triedros(x: np.ndarray) -> np.ndarray:
    """(m, 3, 3): linhas e1, e2, e3 dos quadriláteros `x` (m, 4, 3), sem preferência entre os dois pares de lados."""
    a, b = (v / np.linalg.norm(v, axis=1)[:, None] for v in _diagonais(x))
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

    def avaliar(self, u: np.ndarray, matriz: bool):
        m = len(self.quads)
        ue = u.reshape(-1, 6)[self.quads]
        x = self.x0 + ue[:, :, :3]
        Q = triedros(x).transpose(0, 2, 1) @ self.r0                                 # leva a posição de partida à atual
        d = np.empty((m, 4, 6))
        d[:, :, :3] = (x - x.mean(axis=1, keepdims=True)) @ Q - self.d0
        d[:, :, 3:] = vetor(Q.transpose(0, 2, 1)[:, None] @ rotacao(ue[:, :, 3:]))
        fl, k = self._avaliar(d.reshape(m, 24), matriz)
        fl = fl.reshape(m, 8, 3)
        f = (fl @ Q.transpose(0, 2, 1)).reshape(m, 24)
        if not matriz:
            return f, None
        # nos eixos de partida: δd = δu + W·ω e δf = k·δd + ω × f, com o giro do triedro ω = G·δu
        y = d[:, :, :3] + self.d0
        W = np.concatenate([antissimetrica(y), np.broadcast_to(-np.eye(3), (m, 4, 3, 3))], axis=2).reshape(m, 24, 3)
        G = np.zeros((m, 3, 8, 3))
        G[:, :, ::2] = giro_do_triedro(y, self.r0).reshape(m, 3, 4, 3)
        k = k + (k @ W - antissimetrica(fl).reshape(m, 24, 3)) @ G.reshape(m, 3, 24)
        T = Q[:, None, None]
        k = (T @ k.reshape(m, 8, 3, 8, 3).transpose(0, 1, 3, 2, 4) @ T.transpose(0, 1, 2, 4, 3)).transpose(0, 1, 3, 2, 4).reshape(m, 24, 24)
        return f, (k + k.transpose(0, 2, 1)) / 2
