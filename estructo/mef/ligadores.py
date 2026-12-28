"""MET.12: parafusos, soldas e contato entre chapas, como parcelas não lineares de `nao_linear`. Sem Qt; numpy.

Cada ligador une um ponto da chapa A a um ponto da chapa B. O ponto é uma média de pontos de amostra, cada um interpolado nos quatro
nós do elemento em que cai, com o braço da meia espessura (u + θ × e): as malhas das duas chapas não precisam casar, e a força e o
momento passam em equilíbrio. A força sai do afastamento δ = uB − uA nos eixos do ligador (normal e dois transversais):

- contato: só compressão, com a rigidez E/t̄ por área de influência; sem atrito;
- parafuso: a haste só trabalha à tração, E·Abe/L; o corte e o esmagamento dos furos são molas em série (EN 1993-1-8, Tabela 6.11). Acima
  da resistência, patamar quase plano, como o das chapas;
- solda: molas nas três direções pela garganta, por comprimento de cordão, elásticas.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.mef import cascas_lote as cl
from estructo.mef.malha import MalhaGerada

ENCRUAMENTO = 1e-3                                             # inclinação do patamar ÷ rigidez elástica


class Chapa:
    """Os elementos de uma ou mais áreas de um mesmo plano, para interpolar pontos dele."""

    def __init__(self, g: MalhaGerada, areas) -> None:
        self.g, self.areas = g, tuple(areas)
        self.quads = g.quads[np.isin(g.area, self.areas)]
        self.eixos = g.eixos[self.areas[0]]
        self.origem = g.nos[self.quads[0, 0]]
        self.xy = (g.nos[self.quads] - self.origem) @ self.eixos[:2].T
        self.normal = self.eixos[2]

    def interpolar(self, pts: np.ndarray, folga: float = 1e-6) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(nós (n, 4), pesos (n, 4), dentro (n,)) dos pontos `pts` projetados no plano."""
        q = (np.atleast_2d(pts) - self.origem) @ self.eixos[:2].T
        lo, hi = self.xy.min(axis=1) - folga, self.xy.max(axis=1) + folga
        nos, pesos, ok = np.zeros((len(q), 4), int), np.zeros((len(q), 4)), np.zeros(len(q), bool)
        for k, p in enumerate(q):
            c = np.flatnonzero(((p >= lo) & (p <= hi)).all(axis=1))
            if not len(c):
                continue
            s = np.zeros((len(c), 2))
            for _ in range(12):                                                # inverso da interpolação bilinear
                n = np.stack([(1 + a * s[:, 0]) * (1 + b * s[:, 1]) / 4 for a, b in _CANTOS], axis=1)
                dn = np.stack([[a * (1 + b * s[:, 1]) / 4, b * (1 + a * s[:, 0]) / 4] for a, b in _CANTOS], axis=2)
                r = p - np.einsum("ci,cij->cj", n, self.xy[c])
                s = s + np.linalg.solve(np.einsum("aci,cij->cja", dn, self.xy[c]), r[..., None])[..., 0]
            fora = np.abs(s).max(axis=1)
            j = int(np.argmin(fora))
            if fora[j] <= 1 + 1e-3:
                n = np.array([(1 + a * s[j, 0]) * (1 + b * s[j, 1]) / 4 for a, b in _CANTOS])
                nos[k], pesos[k], ok[k] = self.quads[c[j]], n, True
        return nos, pesos, ok

    def areas_de_influencia(self) -> tuple[np.ndarray, np.ndarray]:
        """(nós da chapa, área de cada um)."""
        a = np.zeros(len(self.g.nos))
        for xi, eta in cl.GAUSS:
            n, d = cl._forma(xi, eta)
            det = np.linalg.det(np.einsum("ij,mjk->mik", d, self.xy))
            np.add.at(a, self.quads, det[:, None] * n)
        nos = np.unique(self.quads)
        return nos, a[nos]


_CANTOS = ((-1, -1), (1, -1), (1, 1), (-1, 1))


@dataclass
class Ponto:
    """Média de amostras: nós (a, 4), pesos (a, 4) que somam 1 no total e o braço `e` (3,) do plano médio até o ligador."""
    nos: np.ndarray
    pesos: np.ndarray
    e: np.ndarray


def ponto(c: Chapa, pts: np.ndarray, e: np.ndarray) -> Ponto | None:
    nos, pesos, ok = c.interpolar(pts)
    if not ok.any():
        return None
    return Ponto(nos[ok], pesos[ok] / ok.sum(), np.asarray(e, float))


def _linha(p: Ponto) -> tuple[np.ndarray, np.ndarray]:
    """(nós, B (3, 6·nós)) de u + θ × e no ponto."""
    nos, onde = np.unique(p.nos, return_inverse=True)
    w = np.bincount(onde.ravel(), p.pesos.ravel(), len(nos))
    x, y, z = p.e
    bloco = np.hstack([np.eye(3), np.array([[0, z, -y], [-z, 0, x], [y, -x, 0]])])       # θ × e
    return nos, (w[:, None, None] * bloco).transpose(1, 0, 2).reshape(3, -1)


@dataclass(frozen=True)
class Lei:
    """Rigidezes (kN/m) e forças de escoamento (kN) de um ligador. Escoamento infinito é ligador elástico."""
    abre: float
    fecha: float
    corte: float
    fy_abre: float = np.inf
    fy_corte: float = np.inf


class Ligadores:
    """Os ligadores do modelo. `lotes` são as parcelas não lineares de `nao_linear`, uma por número de nós, para o parafuso (dezenas
    de nós) não encher a matriz do contato (oito)."""

    def __init__(self) -> None:
        self._itens: list = []
        self.lotes: list[_Lote] = []
        self.solo: list[int] = []                                 # nós com ligador ao chão: o ponto A deles tem peso zero

    def novo(self, a: Ponto, b: Ponto, eixos: np.ndarray, lei: Lei) -> int:
        """`eixos` (3, 3): linhas normal (de A para B), t1 e t2. Devolve o número do ligador."""
        (na, ba), (nb, bb) = _linha(a), _linha(b)
        self._itens.append((np.concatenate([na, nb]), eixos @ np.hstack([-ba, bb]), lei))
        return len(self._itens) - 1

    def mola_de_modo(self, nos: np.ndarray, modo: np.ndarray, rigidez: float) -> int:
        """Mola elástica no deslocamento generalizado Σ `modo` (n, 3) · u dos `nos`, como o empenamento de uma seção."""
        b = np.zeros((3, 6 * len(nos)))
        b[0] = np.hstack([modo, np.zeros((len(nos), 3))]).ravel()
        self._itens.append((np.asarray(nos), b, Lei(rigidez, rigidez, 0.0)))
        return len(self._itens) - 1

    def fechar(self) -> "Ligadores":
        n = np.array([len(i[0]) for i in self._itens])
        self.lotes = [_Lote([self._itens[j] for j in k], k) for k in (np.flatnonzero(n <= 8), *(np.flatnonzero(n == v) for v in
                                                                                             np.unique(n[n > 8]))) if len(k)]
        return self

    def sem_carga(self) -> "Ligadores":
        """Os mesmos ligadores para outra análise, sem o que esta deixou neles."""
        outros = Ligadores()
        outros._itens, outros.solo = self._itens, self.solo
        return outros.fechar()

    def forca_tentada(self) -> np.ndarray:
        """Como `forca`, na última avaliação, aceita ou não."""
        f = np.zeros((len(self._itens), 3))
        for lote in self.lotes:
            f[lote.quais] = lote.tentativa[1]
        return f

    @property
    def forca(self) -> np.ndarray:
        """(n, 3): força de cada ligador nos eixos dele, no último estado aceito (kN); normal positiva é tração."""
        f = np.zeros((len(self._itens), 3))
        for lote in self.lotes:
            f[lote.quais] = lote.forca
        return f


class _Lote:
    def __init__(self, itens: list, quais: np.ndarray) -> None:
        n, k = len(itens), max(len(i[0]) for i in itens)
        self.quais = quais
        self.gl, self.b = np.zeros((n, 6 * k), int), np.zeros((n, 3, 6 * k))
        for j, (nos, b, _) in enumerate(itens):
            nos_k = np.concatenate([nos, np.full(k - len(nos), nos[0])])                # enchimento sem peso
            self.gl[j] = (6 * nos_k[:, None] + np.arange(6)).ravel()
            self.b[j, :, :6 * len(nos)] = b
        self.abre, self.fecha, self.corte, self.fya, self.fyc = (np.array([getattr(i[2], c) for i in itens]) for c in
                                                                 ("abre", "fecha", "corte", "fy_abre", "fy_corte"))
        self.aceito = np.zeros((n, 5))                          # δp normal, δp1, δp2 e o encruamento de cada uma das duas direções
        self.forca = np.zeros((n, 3))
        self.rigidez_inicial = self.avaliar(np.zeros(int(self.gl.max()) + 1), True)[1]

    def podem(self) -> np.ndarray:
        """Onde a rigidez pode não ser zero: a direção normal não se mistura com as transversais."""
        normal, corte = self.b[:, 0] != 0.0, (self.b[:, 1:] != 0.0).any(axis=1)
        return normal[:, :, None] & normal[:, None, :] | corte[:, :, None] & corte[:, None, :]

    def rigidez_do_estado(self) -> np.ndarray:
        """A rigidez elástica do último estado aceito: haste puxada, contato fechado e corte; aberto não segura."""
        C = np.zeros((len(self.forca), 3, 3))
        C[:, 0, 0] = np.where(self.forca[:, 0] > 0, self.abre, np.where(self.forca[:, 0] < 0, self.fecha, 0.0))
        C[:, 1, 1] = C[:, 2, 2] = self.corte
        return np.einsum("nia,nij,njb->nab", self.b, C, self.b, optimize=True)

    def avaliar(self, u: np.ndarray, matriz: bool):
        d = np.einsum("nij,nj->ni", self.b, u[self.gl])
        f, est = np.zeros_like(d), self.aceito.copy()
        C = np.zeros((len(d), 3, 3))
        # normal: tração com patamar; compressão elástica a partir do ponto em que a folga se fecha
        dn = d[:, 0] - est[:, 0]
        tr = (dn > 0) | ((dn == 0) & (self.abre >= self.fecha))
        kn = np.where(tr, self.abre, self.fecha)
        fn = kn * dn
        h = ENCRUAMENTO * self.abre
        lim = self.fya + h * est[:, 3]
        esc = tr & (fn > lim * (1 + 1e-12))
        if esc.any():
            dg = (fn[esc] - lim[esc]) / (self.abre + h)[esc]
            fn[esc] -= self.abre[esc] * dg
            est[esc, 0] += dg
            est[esc, 3] += dg
            kn = np.where(esc, self.abre * h / np.where(self.abre > 0, self.abre + h, 1.0), kn)
        f[:, 0], C[:, 0, 0] = fn, kn
        # corte: isótropo nas duas direções
        dt = d[:, 1:] - est[:, 1:3]
        ft = self.corte[:, None] * dt
        fm = np.linalg.norm(ft, axis=1)
        h = ENCRUAMENTO * self.corte
        lim = self.fyc + h * est[:, 4]
        C[:, 1, 1] = C[:, 2, 2] = self.corte
        esc = fm > lim * (1 + 1e-12)
        if esc.any():
            k, he, t = self.corte[esc], h[esc], ft[esc] / fm[esc][:, None]
            dg = (fm[esc] - lim[esc]) / (k + he)
            r = 1 - k * dg / fm[esc]
            C[esc, 1:, 1:] = (k * r)[:, None, None] * np.eye(2) + (k * k * (dg / fm[esc] - 1 / (k + he)))[:, None, None] * (t[:, :, None] * t[:, None, :])
            ft[esc] *= r[:, None]
            est[esc, 1:3] += dg[:, None] * t
            est[esc, 4] += dg
        f[:, 1:] = ft
        self.tentativa = est, f
        fe = np.einsum("nij,ni->nj", self.b, f)
        return fe, np.einsum("nia,nij,njb->nab", self.b, C, self.b, optimize=True) if matriz else None

    def aceitar(self) -> None:
        self.aceito, self.forca = self.tentativa

    def deformacao(self) -> float:
        return 0.0
