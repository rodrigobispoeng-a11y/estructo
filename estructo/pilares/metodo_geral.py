"""Método geral (U.7a; NBR 6118:2023, 15.8.3.2): barra discretizada com a relação momento-curvatura de cada seção e
a não linearidade geométrica sem aproximação, em flexão composta reta.

Modelo: barra biapoiada de comprimento ℓ (o ℓe do lance), força normal N constante (compressão positiva),
momentos de 1ª ordem lineares entre a base (x = 0) e o topo (x = ℓ) e imperfeição geométrica inicial senoidal
y0(x) = ea·sen(πx/ℓ) (ea = θ1·ℓ/2, 11.3.3.4.2; ou zero quando o M1d,mín da 11.3.3.4.3 já está nos momentos de 1ª
ordem). Equilíbrio na posição deformada: M(x) = M1(x) + N·[y(x) + y0(x)]; compatibilidade: y'' = −1/r(M), y = 0
nos apoios. Curvatura linear por elemento, o que dá nos nós (y[i−1] − 2y[i] + y[i+1])/h² = −(k[i−1] + 4k[i] +
k[i+1])/6 (integração exata da curvatura linear). Newton nos deslocamentos com a tangente dk/dM da lei.

Apoios (U.7c1): além da biapoiada, molas de rotação nos extremos da barra contraventada (incógnitas de momento de
engastamento com compatibilidade de giro; engaste com k infinito) e o balanço engastado na base com topo livre
(y'' = +1/r, braço N·(δ − y), desaprumo θ1·x).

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


APOIO_BIAPOIADA = "biapoiada"
APOIO_BALANCO = "balanco"


def _matrizes(n_el: int, h: float):
    """Barra biapoiada: incógnitas y[1..n−1]; (y[i−1] − 2y[i] + y[i+1])/h² + (k[i−1] + 4k[i] + k[i+1])/6 = 0."""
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


def _matrizes_balanco(n_el: int, h: float):
    """Balanço engastado na base (y = y' = 0 em x = 0), livre no topo; incógnitas y[1..n]. Com y'' = +k e curvatura
    linear por elemento: y[1] = h²(2k[0] + k[1])/6 (integração exata no 1º elemento) e, nos nós internos,
    (y[i−1] − 2y[i] + y[i+1])/h² = (k[i−1] + 4k[i] + k[i+1])/6. Escritas como A·y − B·k = 0."""
    a = np.zeros((n_el, n_el))
    b = np.zeros((n_el, n_el + 1))
    a[0, 0] = 1.0 / h ** 2
    b[0, 0:2] = (2.0 / 6.0, 1.0 / 6.0)
    for i in range(1, n_el):                 # equação do nó interno i (linha i), incógnita y[i] na coluna i − 1
        if i - 2 >= 0:
            a[i, i - 2] = 1.0 / h ** 2
        a[i, i - 1] = -2.0 / h ** 2
        a[i, i] = 1.0 / h ** 2
        b[i, i - 1:i + 2] = (1.0 / 6.0, 4.0 / 6.0, 1.0 / 6.0)
    return a, -b


class _Barra:
    def __init__(self, lei, n, comprimento, m_base, m_topo, imperfeicao, n_elementos, apoio=APOIO_BIAPOIADA,
                 mola_base=0.0, mola_topo=0.0):
        if n_elementos < 2:
            raise ValueError("pelo menos 2 elementos")
        if comprimento <= 0.0:
            raise ValueError("comprimento tem de ser positivo")
        if apoio not in (APOIO_BIAPOIADA, APOIO_BALANCO):
            raise ValueError(f"apoio desconhecido: {apoio}")
        self.lei, self.n, self.apoio = lei, n, apoio
        ne = n_elementos
        self.x = np.linspace(0.0, comprimento, ne + 1)
        self.m1 = m_base + (m_topo - m_base) * self.x / comprimento
        h = comprimento / ne
        if apoio == APOIO_BIAPOIADA:
            self.y0 = imperfeicao * np.sin(math.pi * self.x / comprimento)
            self.a, self.b = _matrizes(ne, h)
            self.e = np.zeros((ne + 1, ne - 1))           # y completo = e·y livre
            self.e[1:-1, :] = np.eye(ne - 1)
            self.braco = self.e.copy()                     # braço da normal: y + y0
            self.braco0 = self.y0.copy()
            self.p_giro1 = None
            self._molas(mola_base, mola_topo, h, comprimento)
        else:
            self.y0 = imperfeicao * self.x / comprimento   # desaprumo θ1·x (11.3.3.4.2, Figura 11.2-c)
            self.a, self.b = _matrizes_balanco(ne, h)
            self.e = np.zeros((ne + 1, ne))
            self.e[1:, :] = np.eye(ne)
            self.braco = -self.e.copy()                    # braço: (δ + y0,topo) − (y + y0)
            self.braco[:, -1] += 1.0
            self.braco0 = self.y0[-1] - self.y0
            if mola_base or mola_topo:
                raise ValueError("molas só na barra biapoiada (o balanço já é engastado na base)")
            self.g = np.zeros_like(self.braco)
            self.p_giro1 = None

    def _molas(self, kb, kt, h, comprimento):
        """Molas de rotação nos extremos da barra contraventada (deslocamento lateral nulo nos dois). Cada mola com
        k > 0 acrescenta a incógnita R (momento de engastamento parcial, kN·m) com a equação de compatibilidade
        (θ − θI) + R/k = 0 no apoio; R entra no momento linearmente: M += R_b·(1 − x/ℓ) + R_t·x/ℓ. k = math.inf é
        engaste. M1 (m_base, m_topo) é o momento de 1ª ordem do pórtico, que já contém a restrição dos extremos: a
        mola restringe só o giro adicional de 2ª ordem, θ − θI, com θI o giro da barra biapoiada sob a curvatura
        k(f·M1) (sem N·y), de modo que na carga nula R = 0 e o M1 fica preservado.
        Giros exatos da curvatura linear: y'(0) = y[1]/h + h(2k[0] + k[1])/6 e y'(ℓ) = −y[n−1]/h − h(2k[n] + k[n−1])/6;
        θI(0) = (1/ℓ)∫(ℓ − s)·kI ds e θI(ℓ) = −(1/ℓ)∫s·kI ds (Simpson, exato para kI linear por elemento);
        R_b = −k_b·(y'(0) − θI(0)) e R_t = +k_t·(y'(ℓ) − θI(ℓ)) (a mola se opõe ao giro do momento positivo)."""
        ne = len(self.x) - 1
        nint = ne - 1
        cols = []
        for nome, k in (("base", kb), ("topo", kt)):
            if k < 0.0:
                raise ValueError(f"mola de rotação negativa na {nome}")
            if k > 0.0:
                cols.append((nome, k))
        nr = len(cols)
        a = np.zeros((nint + nr, nint + nr))
        b = np.zeros((nint + nr, ne + 1))
        a[:nint, :nint] = self.a
        b[:nint, :] = self.b
        g = np.zeros((ne + 1, nint + nr))
        for j, (nome, k) in enumerate(cols):
            lin = col = nint + j
            flex = 0.0 if math.isinf(k) else 1.0 / k
            a[lin, col] = flex
            if nome == "base":
                a[lin, 0] = 1.0 / h
                b[lin, 0:2] = (2.0 * h / 6.0, h / 6.0)
                g[:, col] = 1.0 - self.x / comprimento
            else:
                a[lin, nint - 1] = 1.0 / h
                b[lin, ne - 1:ne + 1] = (h / 6.0, 2.0 * h / 6.0)
                g[:, col] = self.x / comprimento
        # pesos de θI: linha da mola na base usa +θI(0) = wb·kI; no topo, a linha é −y'(ℓ) + R/k, logo −θI(ℓ) = wt·kI
        wb, wt = np.zeros(ne + 1), np.zeros(ne + 1)
        for i in range(ne):
            xa, xb = self.x[i], self.x[i + 1]
            xm = 0.5 * (xa + xb)
            for no, (ca, cm) in ((i, (1.0, 0.5)), (i + 1, (0.0, 0.5))):
                cb = 1.0 - ca
                wb[no] += h / 6.0 * ((comprimento - xa) * ca + 4.0 * (comprimento - xm) * cm
                                     + (comprimento - xb) * cb) / comprimento
                wt[no] += h / 6.0 * (xa * ca + 4.0 * xm * cm + xb * cb) / comprimento
        self.p_giro1 = np.zeros((nint + nr, ne + 1))
        for j, (nome, _) in enumerate(cols):
            self.p_giro1[nint + j] = wb if nome == "base" else wt
        braco = np.zeros((ne + 1, nint + nr))
        braco[:, :nint] = self.braco
        e = np.zeros((ne + 1, nint + nr))
        e[:, :nint] = self.e
        self.a, self.b, self.braco, self.e, self.g = a, b, braco, e, g

    def estado(self, yi, f):
        y = self.e @ yi
        m = f * self.m1 + f * self.n * (self.braco @ yi + self.braco0) + self.g @ yi
        k, dk = np.empty_like(m), np.empty_like(m)
        for i, mi in enumerate(m):
            r = self.lei.curvatura(float(mi))
            if r is None:
                return None
            k[i], dk[i] = r
        res = self.a @ yi + self.b @ k
        if self.p_giro1 is not None and self.p_giro1.any():
            k1 = np.empty_like(m)
            for i, mi in enumerate(f * self.m1):
                r = self.lei.curvatura(float(mi))
                if r is None:
                    return None
                k1[i] = r[0]
            res = res - self.p_giro1 @ k1
        jac = self.a + self.b @ (dk[:, None] * (f * self.n * self.braco + self.g))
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

    def sinal_inicial(self) -> float:
        """Sinal do determinante da tangente na carga nula (referência da estabilidade)."""
        e = self.estado(np.zeros(self.a.shape[0]), 0.0)
        if e is None:
            raise ForaDoDominio("a lei M-1/r não vale em M = 0")
        sinal = np.sign(np.linalg.det(e[4]))
        if sinal == 0.0:
            raise ValueError("tangente singular na carga nula")
        return sinal

    def resultado(self, e, f):
        y, m, k, _, _ = e
        i = int(np.argmax(np.abs(m)))
        return ResultadoBarra(self.x, y, m, k, float(m[i]), float(m[i] - f * self.m1[i]), f)


def _caminho(barra: _Barra, f_alvo: float, passos: int, tol: float, max_iter: int):
    """Continuação de 0 a f_alvo; devolve (último fator estável, yi, estado, perdeu_estabilidade)."""
    yi = np.zeros(barra.a.shape[0])
    sinal0 = barra.sinal_inicial()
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
                   n_elementos: int = 32, passos: int = 10, tol: float = 1e-10, max_iter: int = 60,
                   apoio: str = APOIO_BIAPOIADA, mola_base: float = 0.0, mola_topo: float = 0.0) -> ResultadoBarra:
    """Estado de equilíbrio estável com a carga dada (fator 1), por continuação desde a carga nula. Recusa
    (ForaDoDominio) quando a barra perde a estabilidade ou a seção esgota a relação M-1/r antes de fator 1.

    `apoio`: "biapoiada" (comprimento = ℓe, imperfeição senoidal ea no meio) ou "balanco" (engaste na base e topo
    livre, comprimento = ℓ real do lance, imperfeição = deslocamento θ1·ℓ do topo por desaprumo, com M1 positivo
    empurrando o topo para +y; momento de 2ª ordem N·(δ − y)).
    A fluência (15.8.4, obrigatória para λ > 90) ainda não entra (U.7b, D-229): quem chama tem de trazer M1 com ecc.
    A discretização converge pelo lado contra a segurança (Ncr discreto maior que o exato): manter n ≥ 32."""
    if n <= 0.0:
        raise ForaDoDominio("o método geral do pilar exige N de compressão (N > 0)")
    if hasattr(lei, "n") and not math.isclose(lei.n, n, rel_tol=1e-9):
        raise ValueError("a lei M-1/r da seção foi montada para outro N")
    barra = _Barra(lei, n, comprimento, m_base, m_topo, imperfeicao, n_elementos, apoio, mola_base, mola_topo)
    f, _, e, perdeu = _caminho(barra, 1.0, passos, tol, max_iter)
    if perdeu:
        raise ForaDoDominio(f"sem equilíbrio estável: carga-limite antes da carga dada (último fator estável do "
                            f"caminho {f:.3f}; com a lei da seção, fator só do caminho de continuação)")
    return barra.resultado(e, 1.0)


def carga_limite(lei, *, n: float, comprimento: float, m_base: float, m_topo: float, imperfeicao: float = 0.0,
                 n_elementos: int = 32, f_max: float = 50.0, passos: int = 40, tol: float = 1e-10,
                 apoio: str = APOIO_BIAPOIADA, mola_base: float = 0.0, mola_topo: float = 0.0,
                 max_iter: int = 60, tol_fator: float = 1e-6) -> CargaLimite:
    """Fator de carga limite sobre (N, M1) por continuação e bisseção (ponto limite, ou bifurcação pelo sinal do
    determinante da tangente). Com a `LeiSecao` a lei vale para o N dado, então o fator só faz sentido perto de 1
    (a curva M-1/r muda com N): use para conferir a reserva, não como carga de ruína em N variável."""
    if n <= 0.0:
        raise ForaDoDominio("o método geral do pilar exige N de compressão (N > 0)")
    barra = _Barra(lei, n, comprimento, m_base, m_topo, imperfeicao, n_elementos, apoio, mola_base, mola_topo)
    f, yi, e, perdeu = _caminho(barra, f_max, passos, tol, max_iter)
    if not perdeu:
        raise ForaDoDominio(f"sem carga-limite até o fator {f_max}")
    sinal0 = barra.sinal_inicial()
    lo, hi = f, f + f_max / passos
    while hi - lo > tol_fator * hi:
        mid = 0.5 * (lo + hi)
        r = barra.resolver(mid, yi, tol, max_iter)
        if r is None or np.sign(np.linalg.det(r[1][4])) != sinal0:
            hi = mid
        else:
            lo, (yi, e) = mid, r
    return CargaLimite(lo, barra.resultado(e, lo))
