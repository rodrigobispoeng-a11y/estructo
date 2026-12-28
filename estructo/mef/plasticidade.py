"""MET.11: aço elastoplástico e a casca em camadas da análise das ligações. Sem Qt; numpy.

Material: von Mises em estado plano de tensão, escoamento associado e encruamento isótropo linear; retorno implícito com a tangente
consistente (Simo e Taylor, 1986; Simo e Hughes, *Computational Inelasticity*, 1998, 3.4). A deformação plástica é a equivalente
acumulada, a que se compara com o limite de 5 %.

Casca: a cinemática de `cascas_lote` (a do SAP2000), com a tensão integrada na espessura em vez das rigidezes D·t e D·t³/12. As
camadas são três pontos de Gauss em cada metade da espessura: são exatos o N e o M elásticos e o M de plastificação total
(t²/4·fy), que cinco camadas iguais dariam 4 % menores. Mais dois pontos sem peso nas faces, onde a deformação é máxima. A
bolha da membrana é achada em cada elemento pelo equilíbrio dela. O giro no plano e o apoio elástico seguem lineares.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.mef import cascas_lote as cl

_G, _W = np.polynomial.legendre.leggauss(3)
_Z = np.concatenate([(_G - 1) / 4, (_G + 1) / 4, [-0.5, 0.5]])            # × t, do lado −3 ao +3; as duas faces no fim
_PESO = np.concatenate([_W / 4, _W / 4, [0.0, 0.0]])
_RAIZ = np.sqrt(2.0 / 3.0)
_P = np.array([[2.0, -1.0, 0.0], [-1.0, 2.0, 0.0], [0.0, 0.0, 6.0]]) / 3.0


@dataclass(frozen=True)
class AcoPlastico:
    """Escoamento `fy` (de cálculo, quando a verificação pede) e inclinação do patamar; o padrão é E/1000. MPa."""
    fy: float
    et: float = 200.0


@dataclass
class Estado:
    ep: np.ndarray                             # (..., 3): deformação plástica, com γ12
    alfa: np.ndarray                           # (...): deformação plástica equivalente


class LeiPlana:
    """σ(ε) e a tangente nos pontos (..., 3); as propriedades têm forma que se estende a (...). `h` = E·Et/(E − Et)."""

    def __init__(self, e, nu, fy, h) -> None:
        self.e, self.nu, self.fy, self.h = (np.asarray(x, float) for x in (e, nu, fy, h))
        self.c1, self.c2, self.g = self.e / (1 - self.nu), self.e / (1 + self.nu), self.e / (2 * (1 + self.nu))

    @staticmethod
    def inicial(forma: tuple[int, ...]) -> Estado:
        return Estado(np.zeros((*forma, 3)), np.zeros(forma))

    def _elastica(self, eps: np.ndarray) -> np.ndarray:
        soma, dif = self.c1 * (eps[..., 0] + eps[..., 1]) / 2, self.c2 * (eps[..., 0] - eps[..., 1]) / 2
        return np.stack([soma + dif, soma - dif, self.g * eps[..., 2]], axis=-1)

    def __call__(self, eps: np.ndarray, de: Estado, matriz: bool = True) -> tuple[np.ndarray, np.ndarray | None, Estado]:
        s = self._elastica(eps - de.ep)
        forma = s.shape[:-1]
        a = (s[..., 0] + s[..., 1]) ** 2 / 6
        b = (s[..., 0] - s[..., 1]) ** 2 / 2 + 2 * s[..., 2] ** 2
        raio = _RAIZ * (self.fy + self.h * de.alfa)
        k = np.sqrt(a + b) > raio * (1 + 1e-12)
        dg = np.zeros(forma)
        novo = Estado(de.ep, de.alfa)
        c1, c2, g, h = (np.broadcast_to(x, forma) for x in (self.c1, self.c2, self.g, self.h))
        if k.any():
            ka, kb, r, p, q, hk = a[k], b[k], np.broadcast_to(raio, forma)[k], c1[k] / 3, c2[k], h[k]
            x = np.zeros(len(ka))
            for _ in range(60):                                          # função convexa e decrescente: Newton vem sempre da esquerda
                u, v = 1 / (1 + p * x), 1 / (1 + q * x)
                fi = np.sqrt(ka * u * u + kb * v * v)
                res = fi * (1 - 2 / 3 * hk * x) - r
                if (np.abs(res) <= 1e-13 * r).all():
                    break
                dfi = -(ka * p * u ** 3 + kb * q * v ** 3) / fi
                x = x - res / (dfi * (1 - 2 / 3 * hk * x) - 2 / 3 * hk * fi)
            soma, dif = (s[k, 0] + s[k, 1]) / 2 * u, (s[k, 0] - s[k, 1]) / 2 * v
            s[k] = np.stack([soma + dif, soma - dif, s[k, 2] * v], axis=-1)
            dg[k] = x
            novo = Estado(de.ep.copy(), np.array(np.broadcast_to(de.alfa, forma)))
            novo.ep[k] += x[:, None] * (s[k] @ _P)
            novo.alfa[k] += _RAIZ * x * fi
        if not matriz:
            return s, None, novo
        # Ξ = (C⁻¹ + Δγ·P)⁻¹, nas direções soma, diferença e corte
        m1, m2, m3 = c1 / (1 + c1 / 3 * dg), c2 / (1 + c2 * dg), g / (1 + 2 * g * dg)
        D = np.zeros((*forma, 3, 3))
        D[..., 0, 0] = D[..., 1, 1] = (m1 + m2) / 2
        D[..., 0, 1] = D[..., 1, 0] = (m1 - m2) / 2
        D[..., 2, 2] = m3
        if k.any():
            ps = s[k] @ _P
            n = np.einsum("nij,nj->ni", D[k], ps)
            fi2 = (s[k] * ps).sum(axis=1)
            beta = 2 / 3 * hk * fi2 / (1 - 2 / 3 * hk * x)
            D[k] -= n[:, :, None] * n[:, None, :] / ((ps * n).sum(axis=1) + beta)[:, None, None]
        return s, D, novo


def von_mises(s: np.ndarray) -> np.ndarray:
    return np.sqrt(np.maximum(s[..., 0] ** 2 - s[..., 0] * s[..., 1] + s[..., 1] ** 2 + 3 * s[..., 2] ** 2, 0.0))


class CascaPlastica:
    """Os elementos `lote[quais]` de aço, como parcela não linear de `nao_linear`. `eixos` (m, 3, 3) leva os eixos globais aos da
    área; `fy` e `h` em kN/m². O estado aceito só muda em `aceitar()`: as forças são função só dos deslocamentos e dele."""

    def __init__(self, lote: cl.Lote, eixos: np.ndarray, quads: np.ndarray, fy: np.ndarray, h: np.ndarray, quais: np.ndarray) -> None:
        self.quais, m = quais, len(quais)
        self.gl = (6 * quads[quais][:, :, None] + np.arange(6)).reshape(m, 24)
        t = self.t = lote.t[quais]
        e, nu = lote.e[quais], lote.nu[quais]
        self.D = (e / (1 - nu ** 2))[:, None, None] * np.array([[1.0, 0, 0], [0, 1, 0], [0, 0, 0.5]])
        self.D[:, 0, 1] = self.D[:, 1, 0] = self.D[:, 0, 0] * nu
        self.D[:, 2, 2] *= 1 - nu
        self.atalho = False                                                     # enquanto a rigidez elástica se monta
        self.lei = LeiPlana(*(x[quais][:, None, None] for x in (lote.e, lote.nu, fy, h)))
        self.aceito = LeiPlana.inicial((m, 4, len(_Z)))
        self.bolha, self.convergiu = np.zeros((m, 2)), True
        self.bm, self.bb = np.zeros((2, m, 4, 3, 24))
        self.bi, self.w = np.zeros((m, 4, 3, 2)), np.zeros((m, 4))
        T = np.zeros((m, 24, 24))
        for b in range(0, 24, 3):
            T[:, b:b + 3, b:b + 3] = eixos[quais]
        for g, ponto in enumerate(cl.GAUSS):
            det, _, bm, bi, bb = lote._ponto(*ponto)                        # as funções de forma não são por elemento
            det, bm, bi, bb = det[quais], bm[quais], bi[quais], bb[quais]
            self.bm[:, g][:, :, cl._MEMBRANA], self.bb[:, g][:, :, cl._PLACA] = bm, bb
            self.bi[:, g], self.w[:, g] = bi, det
        self.bm, self.bb = self.bm @ T[:, None], self.bb @ T[:, None]
        self.z, self.p = _Z * t[:, None], _PESO * t[:, None]
        self.linear = np.zeros((m, 24, 24))
        k0 = self._avaliar(np.zeros((m, 24)), True)[1]
        self.linear = T.transpose(0, 2, 1) @ lote.rigidez()[quais] @ T - k0          # giro no plano e apoio elástico
        self.linear[np.abs(self.linear) < 1e-12 * np.abs(k0).max(axis=(1, 2), keepdims=True)] = 0.0
        self.elastica = k0 + self.linear                                        # a tangente de quem nunca escoou
        n = self.D[:, None] * t[:, None, None, None] @ self.bi * self.w[:, :, None, None]
        self.x_u = -np.linalg.solve((self.bi.transpose(0, 1, 3, 2) @ n).sum(axis=1), np.einsum("mgia,mgij->maj", n, self.bm))     # bolha = x_u·u
        self.atalho, self.inicial = True, None

    def _integrar(self, em, eb, bolha, matriz: bool, k=slice(None)):
        """(σ, D, estado) nas camadas e a força da bolha dos elementos `k`."""
        eps = (em + np.einsum("mgij,mj->mgi", self.bi[k], bolha))[:, :, None] + self.z[k][:, None, :, None] * eb[:, :, None]
        lei = self.lei if isinstance(k, slice) else LeiPlana(*(np.broadcast_to(x, (len(self.w), 1, 1))[k] for x in
                                                               (self.lei.e, self.lei.nu, self.lei.fy, self.lei.h)))
        s, D, est = lei(eps, Estado(self.aceito.ep[k], self.aceito.alfa[k]), matriz)
        n = np.einsum("ml,mgli->mgi", self.p[k], s)
        return s, D, est, n, np.einsum("mg,mgij,mgi->mj", self.w[k], self.bi[k], n)

    def _equilibrar_bolha(self, em, eb, quais=None) -> np.ndarray:
        """Newton em cada elemento, com busca: a energia é convexa em `x`, mas no patamar o passo inteiro pode passar muito do mínimo
        e não voltar mais. Só os elementos `quais` andam; None: todos."""
        x = self.bolha.copy()
        escala = (self.lei.fy[:, 0, 0] * self.p.sum(axis=1) * np.abs(self.bi).max(axis=(1, 2, 3)) * self.w.sum(axis=1))
        falta = np.arange(len(x)) if quais is None else quais
        _, D, _, _, r = self._integrar(em[falta], eb[falta], x[falta], True, falta)
        self.convergiu = False
        for _ in range(60):
            sim = np.abs(r).max(axis=1) > 1e-10 * escala[falta]
            if not sim.any():
                self.convergiu = True
                break
            falta, r, D = falta[sim], r[sim], D[sim]
            A = np.einsum("ml,mglij->mgij", self.p[falta], D)
            bi = self.bi[falta]
            dx = -np.linalg.solve(np.einsum("mg,mgia,mgij,mgjb->mab", self.w[falta], bi, A, bi, optimize=True), r[..., None])[..., 0]
            g0 = (r * dx).sum(axis=1)                                    # < 0: a energia desce por dx
            x0, a = x[falta], np.ones(len(falta))
            x[falta] = x0 + dx
            _, D, _, _, r = self._integrar(em[falta], eb[falta], x[falta], True, falta)
            baixo, alto = np.zeros(len(falta)), np.ones(len(falta))
            for _ in range(30):                                          # passou do mínimo: bisseção até a inclinação cair à metade
                g = (r * dx).sum(axis=1)
                k = np.flatnonzero(np.abs(g) > 0.5 * np.abs(g0))
                k = k[(g[k] > 0) | (a[k] < 1)]
                if not len(k):
                    break
                alto[k], baixo[k] = np.where(g[k] > 0, a[k], alto[k]), np.where(g[k] > 0, baixo[k], a[k])
                a[k] = (baixo[k] + alto[k]) / 2
                x[falta[k]] = x0[k] + a[k, None] * dx[k]
                _, D[k], _, _, r[k] = self._integrar(em[falta[k]], eb[falta[k]], x[falta[k]], True, falta[k])
        return x

    def _avaliar(self, ue: np.ndarray, matriz: bool):
        """Quem nunca escoou e continua abaixo do escoamento nas duas faces, onde a tensão é máxima, tem a rigidez pronta. Só os outros se integram nas
        camadas."""
        m = len(ue)
        em, eb = ((b.reshape(m, 12, 24) @ ue[:, :, None]).reshape(m, 4, 3) for b in (self.bm, self.bb))
        if not self.atalho:
            return self._nas_camadas(ue, em, eb, np.arange(m), matriz)
        x = (self.x_u @ ue[:, :, None])[..., 0]
        if (inicial := self._inicial()) is not None:
            x = x + inicial[0]
        ep = self.aceito.ep[:, :, 0] if inicial is not None else 0.0
        no_meio = (em + (self.bi @ x[:, None, :, None])[..., 0] - ep) @ self.D
        curva = eb @ self.D
        s = no_meio[:, :, None] + self.z[:, None, :, None] * curva[:, :, None]
        faces = s[:, :, -2:]
        vm2 = faces[..., 0] ** 2 - faces[..., 0] * faces[..., 1] + faces[..., 1] ** 2 + 3 * faces[..., 2] ** 2
        escoa = np.flatnonzero((self.aceito.alfa.max(axis=(1, 2)) > 0) | (vm2.max(axis=(1, 2)) > self.lei.fy[:, 0, 0] ** 2))
        f = (self.elastica @ ue[:, :, None])[..., 0]
        if inicial is not None:
            f = f + inicial[1]
        self.convergiu, est, k = True, self.aceito, self.elastica
        if len(escoa):
            fe, ke = self._nas_camadas(ue, em, eb, escoa, matriz)
            novo, xe, se = self.tentativa
            est = Estado(est.ep.copy(), est.alfa.copy())
            est.ep[escoa], est.alfa[escoa], x[escoa], s[escoa], f[escoa] = novo.ep, novo.alfa, xe, se, fe
            if matriz:
                k = k.copy()
                k[escoa] = ke
        self.tentativa = est, x, s
        return f, k if matriz else None

    def _inicial(self) -> tuple[np.ndarray, np.ndarray] | None:
        """(bolha, forças) da deformação inicial, a da tensão residual, em quem ainda não escoou: é a mesma em toda a espessura."""
        if self.inicial is None:
            ep = self.aceito.ep[:, :, 0]
            if not ep.any():
                self.inicial = ()
            else:
                n = -(ep @ self.D) * (self.t[:, None] * self.w)[:, :, None]                            # × dA
                rigida = self.D[:, None] * (self.t[:, None] * self.w)[:, :, None, None] @ self.bi
                x = -np.linalg.solve((self.bi.transpose(0, 1, 3, 2) @ rigida).sum(axis=1), np.einsum("mgij,mgi->mj", self.bi, n)[..., None])[..., 0]
                self.inicial = x, np.einsum("mgij,mgi->mj", self.bm, n + (rigida @ x[:, None, :, None])[..., 0])
        return self.inicial or None

    def _nas_camadas(self, ue: np.ndarray, em: np.ndarray, eb: np.ndarray, q: np.ndarray, matriz: bool):
        """Forças e tangente dos elementos `q`, com a tensão integrada na espessura."""
        x = self._equilibrar_bolha(em, eb, q)[q]
        s, D, est, n, _ = self._integrar(em[q], eb[q], x, matriz, q)
        self.tentativa = est, x, s
        w, bm, bb, bi, p, z = self.w[q], self.bm[q], self.bb[q], self.bi[q], self.p[q], self.z[q]
        m = np.einsum("ml,ml,mgli->mgi", p, z, s)
        f = np.einsum("mg,mgij,mgi->mj", w, bm, n) + np.einsum("mg,mgij,mgi->mj", w, bb, m) + np.einsum("mij,mj->mi", self.linear[q], ue[q])
        if not matriz:
            return f, None
        w = w[:, :, None, None]
        A, B, C = (np.einsum("ml,mglij->mgij", p * z ** k, D) * w for k in range(3))
        ab, bc = A @ bm + B @ bb, B @ bm + C @ bb
        k = (bm.transpose(0, 1, 3, 2) @ ab + bb.transpose(0, 1, 3, 2) @ bc).sum(axis=1) + self.linear[q]
        kci = (ab.transpose(0, 1, 3, 2) @ bi).sum(axis=1)
        kii = (bi.transpose(0, 1, 3, 2) @ A @ bi).sum(axis=1)
        return f, k - kci @ np.linalg.solve(kii, kci.transpose(0, 2, 1))

    # ------------------------------------------------------------------ parcela não linear
    def avaliar(self, u: np.ndarray, matriz: bool):
        """Forças (m, 24) e, com `matriz`, a tangente (m, 24, 24) nos GL `gl`."""
        return self._avaliar(u[self.gl], matriz)

    def aceitar(self) -> None:
        """O estado da última avaliação passa a ser o de partida."""
        self.aceito, self.bolha, self.tensao = self.tentativa

    def ate_escoar(self, u: np.ndarray) -> float:
        """Quantas vezes os deslocamentos elásticos `u` cabem antes do primeiro escoamento."""
        self.avaliar(u * 1e-6, False)
        vm = von_mises(self.tentativa[2])
        return float((np.broadcast_to(self.lei.fy, vm.shape) / np.maximum(vm, 1e-30)).min()) * 1e-6

    def deformacao(self) -> float:
        """A maior deformação plástica equivalente da última avaliação."""
        return float(self.tentativa[0].alfa.max(initial=0.0))
