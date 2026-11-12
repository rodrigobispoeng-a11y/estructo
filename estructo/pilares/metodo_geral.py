"""Método geral (U.7a; NBR 6118:2023, 15.8.3.2): barra discretizada com a relação momento-curvatura de cada seção e
a não linearidade geométrica sem aproximação, em flexão composta reta.

Modelo: barra biapoiada de comprimento ℓ (o ℓe do lance), força normal N constante (compressão positiva),
momentos de 1ª ordem lineares entre a base (x = 0) e o topo (x = ℓ) e imperfeição geométrica inicial senoidal
y0(x) = ea·sen(πx/ℓ) (ea = θ1·ℓ/2, 11.3.3.4.2; ou zero quando o M1d,mín da 11.3.3.4.3 já está nos momentos de 1ª
ordem). Equilíbrio na posição deformada: M(x) = M1(x) + N·[y(x) + y0(x)]; compatibilidade: y'' = −1/r(M), y = 0
nos apoios. Curvatura linear por elemento, o que dá nos nós (y[i−1] − 2y[i] + y[i+1])/h² = −(k[i−1] + 4k[i] +
k[i+1])/6 (integração exata da curvatura linear). Newton nos deslocamentos com a tangente dk/dM da lei.

Estabilidade: a carga é aplicada em passos proporcionais (N e M1 juntos) e o sinal do determinante da matriz
tangente é acompanhado desde a carga nula; a troca de sinal, ou a falta de equilíbrio (momento além do pico da
relação M-1/r), marca a carga-limite (ponto limite ou bifurcação), achada por bisseção no fator de carga.

Leis M-1/r: `LeiElastica` (EI constante, para os oráculos de viga-coluna e de Euler) e `LeiSecao` (seção armada do
núcleo, diagrama de 2ª ordem e formulação de segurança da 15.3.1: curva em N/γf3, curvatura do momento M/γf3; D-223).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.pilares.pilar_padrao import ForaDoDominio


class LeiElastica:
    """1/r = M/EI (kN·m², para os oráculos)."""

    def __init__(self, ei: float):
        if ei <= 0.0:
            raise ValueError("EI tem de ser positivo")
        self.ei = ei

    def curvatura(self, m: float) -> tuple[float, float] | None:
        return m / self.ei, 1.0 / self.ei


class LeiSecao:
    """Relação M-1/r da seção armada em N = n (kN) no plano do momento de direção β (rad, de +My para +Mx), dos
    dois lados (β e β + π), interpolada linearmente entre pontos da curva do U.4 até o pico de momento. Formulação de
    segurança da 15.3.1: curva no diagrama de 2ª ordem com N/γf3 e curvatura do momento M/γf3. `fluencia_ef` = φef
    alonga o diagrama do concreto (U.7b2, alternativa da literatura ao ecc da 15.8.4; D-229); com ele, não somar
    também o ecc. A fluência que o concreto da seção já trouxer é substituída por `fluencia_ef`."""

    def __init__(self, secao, n: float, beta: float, gama_f3: float = 1.1, n_pontos: int = 120,
                 fluencia_ef: float = 0.0):
        from estructo.concreto.secao.materiais import DIAGRAMA_SEGUNDA_ORDEM
        from estructo.concreto.secao.momento_curvatura import SemEquilibrio, curva_momento_curvatura

        seg = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_SEGUNDA_ORDEM, fluencia=fluencia_ef))
        self.gama_f3 = gama_f3
        self.fluencia_ef = fluencia_ef
        self.n = n
        lados = []
        for b in (beta, beta + math.pi):
            try:
                pts = curva_momento_curvatura(seg, n / gama_f3, b, n_pontos=n_pontos)
            except SemEquilibrio as erro:
                raise ForaDoDominio(f"sem relação N-M-1/r para N/γf3 = {n / gama_f3:.1f} kN: {erro}") from erro
            ms, ks = [pts[0].momento], [pts[0].curvatura]
            for p in pts[1:]:
                if p.momento <= ms[-1]:              # pico da curva: daí em diante não há equilíbrio estável
                    break
                ms.append(p.momento)
                ks.append(p.curvatura)
            lados.append((np.array(ms), np.array(ks)))
        (mp, kp), (mn, kn) = lados
        m0 = 0.5 * (mp[0] - mn[0])                   # M(1/r = 0) de cada lado (zero no centroide)
        self._m = np.concatenate([-mn[:0:-1], [m0], mp[1:]])
        self._k = np.concatenate([-kn[:0:-1], [0.0], kp[1:]])
        self.m_pico_pos = float(mp[-1]) * gama_f3
        self.m_pico_neg = -float(mn[-1]) * gama_f3

    def curvatura(self, m: float) -> tuple[float, float] | None:
        mg = m / self.gama_f3
        if not self._m[0] <= mg <= self._m[-1]:
            return None
        i = int(np.clip(np.searchsorted(self._m, mg) - 1, 0, len(self._m) - 2))
        dm = self._m[i + 1] - self._m[i]
        inc = (self._k[i + 1] - self._k[i]) / dm
        return float(self._k[i] + inc * (mg - self._m[i])), inc / self.gama_f3


@dataclass(frozen=True)
class ResultadoBarra:
    x: np.ndarray            # m, da base (0) ao topo (ℓ)
    y: np.ndarray            # m, deslocamento de 2ª ordem (sem a imperfeição)
    momento: np.ndarray      # kN·m, M1 + N·(y + y0)
    curvatura: np.ndarray    # 1/m
    m_max: float             # maior |M| no lance, com sinal
    m2_max: float            # parcela de 2ª ordem N·(y + y0) na seção de m_max
    fator: float             # fator de carga alcançado (1 = carga dada)


@dataclass(frozen=True)
class CargaLimite:
    fator: float             # fator de carga limite sobre (N, M1)
    ultimo: ResultadoBarra   # último estado estável


def _matrizes(n_el: int, h: float):
    nint = n_el - 1
    a = np.zeros((nint, nint))
    b = np.zeros((nint, n_el + 1))
    for j in range(nint):
        a[j, j] = -2.0 / h ** 2
        if j > 0:
            a[j, j - 1] = 1.0 / h ** 2
        if j < nint - 1:
            a[j, j + 1] = 1.0 / h ** 2
        b[j, j:j + 3] = (1.0 / 6.0, 4.0 / 6.0, 1.0 / 6.0)   # nós j, j+1, j+2 (interno j+1)
    return a, b


class _Barra:
    def __init__(self, lei, n, comprimento, m_base, m_topo, imperfeicao, n_elementos):
        if n_elementos < 2:
            raise ValueError("pelo menos 2 elementos")
        if comprimento <= 0.0:
            raise ValueError("comprimento tem de ser positivo")
        self.lei, self.n = lei, n
        self.x = np.linspace(0.0, comprimento, n_elementos + 1)
        self.m1 = m_base + (m_topo - m_base) * self.x / comprimento
        self.y0 = imperfeicao * np.sin(math.pi * self.x / comprimento)
        self.a, self.b = _matrizes(n_elementos, comprimento / n_elementos)

    def estado(self, yi, f):
        y = np.concatenate([[0.0], yi, [0.0]])
        m = f * self.m1 + f * self.n * (y + self.y0)
        k, dk = np.empty_like(m), np.empty_like(m)
        for i, mi in enumerate(m):
            r = self.lei.curvatura(float(mi))
            if r is None:
                return None
            k[i], dk[i] = r
        res = self.a @ yi + self.b @ k
        jac = self.a + (self.b[:, 1:-1] * (f * self.n * dk[1:-1]))
        return y, m, k, res, jac

    def resolver(self, f, yi, tol, max_iter):
        """Newton com busca linear; devolve (yi, estado) ou None sem equilíbrio."""
        e = self.estado(yi, f)
        if e is None:
            return None
        escala = max(float(np.max(np.abs(self.b @ np.abs(e[2])))), 1e-300)
        for _ in range(max_iter):
            y, m, k, res, jac = e
            if np.linalg.norm(res, np.inf) <= tol * escala:
                return yi, e
            try:
                d = np.linalg.solve(jac, -res)
            except np.linalg.LinAlgError:
                return None
            passo, n0 = 1.0, np.linalg.norm(res)
            while passo > 1e-6:
                e2 = self.estado(yi + passo * d, f)
                if e2 is not None and np.linalg.norm(e2[3]) < n0:
                    break
                passo *= 0.5
            else:
                return None
            yi, e = yi + passo * d, e2
        return None

    def resultado(self, e, f):
        y, m, k, _, _ = e
        i = int(np.argmax(np.abs(m)))
        return ResultadoBarra(self.x, y, m, k, float(m[i]), float(f * self.n * (y[i] + self.y0[i])), f)


def _caminho(barra: _Barra, f_alvo: float, passos: int, tol: float, max_iter: int):
    """Continuação de 0 a f_alvo; devolve (último fator estável, yi, estado, perdeu_estabilidade)."""
    yi = np.zeros(len(barra.x) - 2)
    sinal0 = np.sign(np.linalg.det(barra.a))
    f_ok, e_ok = 0.0, None
    df = f_alvo / passos
    f = 0.0
    while f < f_alvo - 1e-15:
        f_novo = min(f + df, f_alvo)
        r = barra.resolver(f_novo, yi, tol, max_iter)
        if r is None or np.sign(np.linalg.det(r[1][4])) != sinal0:
            return f_ok, yi, e_ok, True
        yi, e_ok = r
        f = f_ok = f_novo
    return f_ok, yi, e_ok, False


def analisar_barra(lei, *, n: float, comprimento: float, m_base: float, m_topo: float, imperfeicao: float = 0.0,
                   n_elementos: int = 32, passos: int = 10, tol: float = 1e-10, max_iter: int = 60
                   ) -> ResultadoBarra:
    """Estado de equilíbrio estável com a carga dada (fator 1), por continuação desde a carga nula. Recusa
    (ForaDoDominio) quando a barra perde a estabilidade ou a seção esgota a relação M-1/r antes de fator 1.
    A fluência (15.8.4, obrigatória para λ > 90) ainda não entra (U.7b, D-229): quem chama tem de trazer M1 com ecc.
    A discretização converge pelo lado contra a segurança (Ncr discreto maior que o exato): manter n ≥ 32."""
    if n <= 0.0:
        raise ForaDoDominio("o método geral do pilar exige N de compressão (N > 0)")
    if hasattr(lei, "n") and not math.isclose(lei.n, n, rel_tol=1e-9):
        raise ValueError("a lei M-1/r da seção foi montada para outro N")
    barra = _Barra(lei, n, comprimento, m_base, m_topo, imperfeicao, n_elementos)
    f, _, e, perdeu = _caminho(barra, 1.0, passos, tol, max_iter)
    if perdeu:
        raise ForaDoDominio(f"sem equilíbrio estável: carga-limite antes da carga dada (último fator estável do "
                            f"caminho {f:.3f}; com a lei da seção, fator só do caminho de continuação)")
    return barra.resultado(e, 1.0)


def carga_limite(lei, *, n: float, comprimento: float, m_base: float, m_topo: float, imperfeicao: float = 0.0,
                 n_elementos: int = 32, f_max: float = 50.0, passos: int = 40, tol: float = 1e-10,
                 max_iter: int = 60, tol_fator: float = 1e-6) -> CargaLimite:
    """Fator de carga limite sobre (N, M1) por continuação e bisseção (ponto limite, ou bifurcação pelo sinal do
    determinante da tangente). Com a `LeiSecao` a lei vale para o N dado, então o fator só faz sentido perto de 1
    (a curva M-1/r muda com N): use para conferir a reserva, não como carga de ruína em N variável."""
    if n <= 0.0:
        raise ForaDoDominio("o método geral do pilar exige N de compressão (N > 0)")
    barra = _Barra(lei, n, comprimento, m_base, m_topo, imperfeicao, n_elementos)
    f, yi, e, perdeu = _caminho(barra, f_max, passos, tol, max_iter)
    if not perdeu:
        raise ForaDoDominio(f"sem carga-limite até o fator {f_max}")
    sinal0 = np.sign(np.linalg.det(barra.a))
    lo, hi = f, f + f_max / passos
    while hi - lo > tol_fator * hi:
        mid = 0.5 * (lo + hi)
        r = barra.resolver(mid, yi, tol, max_iter)
        if r is None or np.sign(np.linalg.det(r[1][4])) != sinal0:
            hi = mid
        else:
            lo, (yi, e) = mid, r
    return CargaLimite(lo, barra.resultado(e, lo))
