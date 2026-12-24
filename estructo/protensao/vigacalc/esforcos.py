"""Esforços de uma viga contínua a partir das cargas (como no Ftool): reações, momento fletor
M(x), força cortante V(x), a envoltória com a carga variável alternada nos tramos e a
deformada para a flecha. Função pura, sem Streamlit.

Unidades da tela: m, tf e tf/m. Cargas para baixo são positivas; o momento é positivo quando
traciona a face inferior e V = dM/dx. A viga tem um ou mais tramos com EI constante, apoios
simples nos nós internos e, em cada extremidade, apoio simples, engaste, pilar (engaste
elástico com a rigidez dos lances de pilar, 14.6.7.1) ou ponta livre (balanço). O cálculo é
pelo método dos deslocamentos, exato para EI constante (decisões D25 e D28).

As cargas são g e q uniformes em cada tramo, pontuais e distribuídas parciais (trapezoidais) em
qualquer posição, com x medido a partir da extremidade esquerda da viga.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

G, Q = "g", "q"
TIPOS = {G: "Permanente (g)", Q: "Variável (q)"}
VAO, APOIO = "vao", "apoio"
SECOES = {VAO: "Momento positivo máximo (vão)", APOIO: "Momento negativo (apoio)"}
SIMPLES, ENGASTE, PILAR, LIVRE = "apoio", "engaste", "pilar", "livre"
PONTOS = 800                      # divisões de um tramo para os diagramas e a deformada
_GAUSS = ((-math.sqrt(0.6), 5 / 9), (0.0, 8 / 9), (math.sqrt(0.6), 5 / 9))
_TOL = 1e-9


class ErroCargas(ValueError):
    """Carga, vão ou vinculação impossível; a mensagem vai para a tela."""


@dataclass(frozen=True)
class Pontual:
    x: float                      # m, a partir da extremidade esquerda da viga
    p: float                      # tf, para baixo
    tipo: str = G


@dataclass(frozen=True)
class Distribuida:
    """Carga distribuída parcial, linear de w1 em x1 a w2 em x2 (trapezoidal)."""
    x1: float                     # m
    x2: float
    w1: float                     # tf/m, para baixo
    w2: float
    tipo: str = G


@dataclass(frozen=True)
class Tramo:
    vao: float                    # m, vão efetivo
    g: float = 0.0                # tf/m em todo o tramo
    q: float = 0.0


@dataclass(frozen=True)
class Pilar:
    """Lances de pilar num apoio extremo (14.6.7.1): r = I/(ℓ/2), com ℓ a altura do lance."""
    b: float                      # cm, dimensão do pilar perpendicular ao eixo da viga
    t: float                      # cm, dimensão na direção da viga (largura do apoio)
    l_sup: float                  # m, altura do lance de cima (0 = sem pilar acima)
    l_inf: float                  # m, altura do lance de baixo

    @property
    def inercia(self) -> float:
        """I do pilar em m⁴ (flexão no plano da viga)."""
        return self.b * self.t ** 3 / 12.0 / 1e8

    def _r(self, lance: float) -> float:
        return self.inercia / (lance / 2.0) if lance > 0 else 0.0

    @property
    def r_sup(self) -> float:
        return self._r(self.l_sup)

    @property
    def r_inf(self) -> float:
        return self._r(self.l_inf)


@dataclass
class Modelo:
    tramos: list[Tramo]
    ext: tuple[str, str] = (SIMPLES, SIMPLES)
    pontuais: list[Pontual] = field(default_factory=list)
    distribuidas: list[Distribuida] = field(default_factory=list)
    pilares: tuple[Pilar | None, Pilar | None] = (None, None)
    i_viga: float = 0.0           # m⁴, inércia da viga (só entra com pilares)

    @property
    def n(self) -> int:
        return len(self.tramos)

    @property
    def nos(self) -> list[float]:
        xs = [0.0]
        for t in self.tramos:
            xs.append(xs[-1] + t.vao)
        return xs

    @property
    def comprimento(self) -> float:
        return self.nos[-1]

    def balanco(self, k: int) -> bool:
        return ((k == 0 and self.ext[0] == LIVRE)
                or (k == self.n - 1 and self.ext[1] == LIVRE))

    def apoiado(self, j: int) -> bool:
        """O nó j tem apoio (deslocamento vertical impedido)."""
        if 0 < j < self.n:
            return True
        return self.ext[0 if j == 0 else 1] != LIVRE

    def mola(self, j: int) -> float:
        """Rigidez à rotação do pilar no nó extremo j, em unidades de EI da viga: K = 4E(r_sup +
        r_inf), a que reproduz o coeficiente da 14.6.7.1 com a outra ponta do tramo engastada."""
        if 0 < j < self.n:
            return 0.0
        lado = 0 if j == 0 else 1
        p = self.pilares[lado]
        if self.ext[lado] != PILAR or p is None or self.i_viga <= 0:
            return 0.0
        return 4.0 * (p.r_sup + p.r_inf) / self.i_viga

    def redistribuivel(self, j: int) -> bool:
        """O momento no nó j é hiperestático (pode ser redistribuído): nó interno ou extremidade
        engastada (ou em pilar), sem balanço ao lado (aí o momento é isostático)."""
        vizinhos = [k for k in (j - 1, j) if 0 <= k < self.n]
        if any(self.balanco(k) for k in vizinhos):
            return False
        if 0 < j < self.n:
            return True
        lado = 0 if j == 0 else 1
        return self.ext[lado] == ENGASTE or (self.ext[lado] == PILAR and self.mola(j) > 0)

    def esquema(self, k: int) -> str:
        """Vinculação equivalente do tramo k (parametros.TRAMOS): balanço, biapoiado, com
        momento numa extremidade ou nas duas (continuidade ou engaste)."""
        if self.balanco(k):
            return "balanco"
        cont = [k > 0 or self.ext[0] in (ENGASTE, PILAR),
                k < self.n - 1 or self.ext[1] in (ENGASTE, PILAR)]
        return ("duas_extremidades" if all(cont) else "uma_extremidade" if any(cont)
                else "biapoiado")

    def tramo_de(self, x: float) -> int:
        """Tramo onde fica a abscissa x (no nó interno, o da direita)."""
        nos = self.nos
        for k in range(self.n):
            if x < nos[k + 1] - _TOL:
                return k
        return self.n - 1


@dataclass
class Diagramas:
    """Esforços de um caso de carga ao longo da viga."""
    x: list[float]                # m (cada carga pontual e cada nó interno aparecem duas vezes)
    m: list[float]                # tf·m
    v: list[float]                # tf
    reacoes: list[float]          # tf, por nó (0 na ponta livre)
    desloc: list[float]           # deslocamento vertical dos nós (EI = 1, para cima), tf·m³
    faixas: list[tuple[int, int]]  # índices (início, fim) de cada tramo em x

    @property
    def ra(self) -> float:
        return self.reacoes[0]

    @property
    def rb(self) -> float:
        return self.reacoes[-1]

    @property
    def ma(self) -> float:
        return self.m[0]

    @property
    def mb(self) -> float:
        return self.m[-1]

    def __add__(self, o: Diagramas) -> Diagramas:
        return Diagramas(self.x, _soma(self.m, o.m), _soma(self.v, o.v),
                         _soma(self.reacoes, o.reacoes), _soma(self.desloc, o.desloc),
                         self.faixas)

    def vezes(self, f: float) -> Diagramas:
        return Diagramas(self.x, [f * a for a in self.m], [f * a for a in self.v],
                         [f * a for a in self.reacoes], [f * a for a in self.desloc],
                         self.faixas)


def _soma(a: list[float], b: list[float]) -> list[float]:
    return [p + q for p, q in zip(a, b)]


def _br(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


# ---------------------------------------------------------------- cargas por tramo


@dataclass
class _Cargas:
    """Cargas de um caso num tramo, em coordenadas locais (0 a L)."""
    pontos: list[tuple[float, float]] = field(default_factory=list)         # (a, P)
    trechos: list[tuple[float, float, float, float]] = field(default_factory=list)


def _w(t: tuple[float, float, float, float], s: float) -> float:
    a1, a2, w1, w2 = t
    return w1 + (w2 - w1) * (s - a1) / (a2 - a1)


def _gauss(f, a: float, b: float) -> float:
    """Integral de f em [a, b] por Gauss com 3 pontos (exata até o grau 5)."""
    if b <= a:
        return 0.0
    c, h = (a + b) / 2.0, (b - a) / 2.0
    return h * sum(p * f(c + h * r) for r, p in _GAUSS)


def _engaste(L: float, c: _Cargas) -> list[float]:
    """Forças de engaste perfeito (reações dos nós sobre a barra): [Fy_i, M_i, Fy_j, M_j],
    para cima e anti-horário positivos."""
    def ponto(a: float, p: float) -> list[float]:
        b = L - a
        return [p * b * b * (3 * a + b) / L ** 3, p * a * b * b / L ** 2,
                p * a * a * (a + 3 * b) / L ** 3, -p * a * a * b / L ** 2]

    f = [0.0] * 4
    for a, p in c.pontos:
        f = _soma(f, ponto(a, p))
    for t in c.trechos:
        for i in range(4):
            f[i] += _gauss(lambda s, i=i: ponto(s, _w(t, s))[i], t[0], t[1])
    return f


def _por_tramo(m: Modelo, pontuais: list[Pontual], distr: list[Distribuida],
               unif: list[float]) -> list[_Cargas]:
    """Distribui as cargas globais nos tramos (as parciais são cortadas nos nós)."""
    nos = m.nos
    cs = [_Cargas() for _ in range(m.n)]
    for k, w in enumerate(unif):
        if w:
            cs[k].trechos.append((0.0, m.tramos[k].vao, w, w))
    for c in pontuais:
        k = m.tramo_de(c.x)
        cs[k].pontos.append((min(max(c.x - nos[k], 0.0), m.tramos[k].vao), c.p))
    for d in distr:
        for k in range(m.n):
            a, b = max(d.x1, nos[k]), min(d.x2, nos[k + 1])
            if b - a <= _TOL:
                continue
            wa = d.w1 + (d.w2 - d.w1) * (a - d.x1) / (d.x2 - d.x1)
            wb = d.w1 + (d.w2 - d.w1) * (b - d.x1) / (d.x2 - d.x1)
            cs[k].trechos.append((a - nos[k], b - nos[k], wa, wb))
    return cs


# ---------------------------------------------------------------- método dos deslocamentos


def _resolver(a: list[list[float]], b: list[float]) -> list[float]:
    """Eliminação de Gauss com pivotamento parcial; erro se o sistema for singular."""
    n = len(b)
    a = [linha[:] + [b[i]] for i, linha in enumerate(a)]
    escala = max((abs(v) for linha in a for v in linha[:n]), default=1.0) or 1.0
    for c in range(n):
        p = max(range(c, n), key=lambda i: abs(a[i][c]))
        if abs(a[p][c]) < 1e-10 * escala:
            raise ErroCargas("A viga é instável (hipostática): confira os apoios das "
                             "extremidades.")
        a[c], a[p] = a[p], a[c]
        for i in range(c + 1, n):
            f = a[i][c] / a[c][c]
            if f:
                for j in range(c, n + 1):
                    a[i][j] -= f * a[c][j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (a[i][n] - sum(a[i][j] * x[j] for j in range(i + 1, n))) / a[i][i]
    return x


def _rigidez(L: float) -> list[list[float]]:
    return [[12 / L ** 3, 6 / L ** 2, -12 / L ** 3, 6 / L ** 2],
            [6 / L ** 2, 4 / L, -6 / L ** 2, 2 / L],
            [-12 / L ** 3, -6 / L ** 2, 12 / L ** 3, -6 / L ** 2],
            [6 / L ** 2, 2 / L, -6 / L ** 2, 4 / L]]


def _abscissas(L: float, cs: list[_Cargas], pontos: int) -> list[tuple[float, bool]]:
    """Abscissas locais do tramo: (x, à direita do salto). As pontuais internas aparecem duas
    vezes (esquerda e direita do salto de V)."""
    xs = {L * i / pontos for i in range(pontos + 1)}
    internas = set()
    for c in cs:
        for a, _ in c.pontos:
            xs.add(a)
            if _TOL < a < L - _TOL:
                internas.add(a)
        for t in c.trechos:
            xs |= {t[0], t[1]}
    saida = []
    for x in sorted(xs):
        saida.append((x, False))
        if x in internas:
            saida.append((x, True))
    return saida


def _esforcos_locais(x: float, direita: bool, fy: float, mi: float, c: _Cargas
                     ) -> tuple[float, float]:
    """M(x) e V(x) no tramo, pelas forças na extremidade esquerda e pelas cargas até x."""
    m = -mi + fy * x
    v = fy
    for a, p in c.pontos:
        if a < x - _TOL or (abs(a - x) <= _TOL and (direita or a <= _TOL)):
            m -= p * (x - a)
            v -= p
    for t in c.trechos:
        u = min(x, t[1])
        m -= _gauss(lambda s: _w(t, s) * (x - s), t[0], u)
        v -= _gauss(lambda s: _w(t, s), t[0], u)
    return m, v


def _caso(m: Modelo, cs: list[_Cargas], todas: list[list[_Cargas]], pontos: int
          ) -> Diagramas:
    """Resolve um caso de carga e devolve os diagramas nas abscissas de todos os casos."""
    n_nos = m.n + 1
    gl = 2 * n_nos
    K = [[0.0] * gl for _ in range(gl)]
    F = [0.0] * gl
    fixas = []
    for k, t in enumerate(m.tramos):
        ke = _rigidez(t.vao)
        fe = _engaste(t.vao, cs[k])
        fixas.append(fe)
        idx = [2 * k, 2 * k + 1, 2 * k + 2, 2 * k + 3]
        for i in range(4):
            F[idx[i]] -= fe[i]
            for j in range(4):
                K[idx[i]][idx[j]] += ke[i][j]
    presos = set()
    for j in range(n_nos):
        if m.apoiado(j):
            presos.add(2 * j)
        if j in (0, m.n):
            if m.ext[0 if j == 0 else 1] == ENGASTE:
                presos.add(2 * j + 1)
            K[2 * j + 1][2 * j + 1] += m.mola(j)
    livres = [i for i in range(gl) if i not in presos]
    d = [0.0] * gl
    if livres:
        sol = _resolver([[K[i][j] for j in livres] for i in livres], [F[i] for i in livres])
        for i, val in zip(livres, sol):
            d[i] = val

    xs, ms, vs, faixas = [], [], [], []
    reac = [0.0] * n_nos
    nos = m.nos
    for k, t in enumerate(m.tramos):
        de = d[2 * k: 2 * k + 4]
        ke = _rigidez(t.vao)
        f = [sum(ke[i][j] * de[j] for j in range(4)) + fixas[k][i] for i in range(4)]
        reac[k] += f[0]
        reac[k + 1] += f[2]
        ini = len(xs)
        for x, direita in _abscissas(t.vao, [c[k] for c in todas], pontos):
            mm, vv = _esforcos_locais(x, direita, f[0], f[1], cs[k])
            xs.append(nos[k] + x)
            ms.append(mm)
            vs.append(vv)
        faixas.append((ini, len(xs) - 1))
    reac = [r if m.apoiado(j) else 0.0 for j, r in enumerate(reac)]
    return Diagramas(xs, ms, vs, reac, [d[2 * j] for j in range(n_nos)], faixas)


def redistribuir(d: Diagramas, m: Modelo, delta: float) -> Diagramas:
    """Momentos dos nós hiperestáticos reduzidos a δ·M e os vãos reequilibrados (14.6.4.3)."""
    if delta >= 1.0:
        return d
    ms, vs = d.m[:], d.v[:]
    reac = d.reacoes[:]
    for k, (a, b) in enumerate(d.faixas):
        L = m.tramos[k].vao
        dl = (1 - delta) * d.m[a] if m.redistribuivel(k) else 0.0
        dr = (1 - delta) * d.m[b] if m.redistribuivel(k + 1) else 0.0
        if not dl and not dr:
            continue
        x0 = d.x[a]
        dv = -(dr - dl) / L
        for i in range(a, b + 1):
            xi = (d.x[i] - x0) / L
            ms[i] -= dl * (1 - xi) + dr * xi
            vs[i] += dv
        reac[k] += dv
        reac[k + 1] -= dv
    return Diagramas(d.x, ms, vs, reac, d.desloc, d.faixas)


# ---------------------------------------------------------------- resultado


@dataclass
class Esforcos:
    modelo: Modelo
    dg: Diagramas                 # cargas permanentes, com a redistribuição (ELU)
    qs: list[Diagramas]           # variável em cada tramo, com a redistribuição (ELU)
    k: int = 0                    # tramo da seção do Mk
    alternar: bool = True         # carga variável alternada nos tramos (envoltória)
    secao: str = VAO
    i_sec: int = 0                # índice da seção em x
    avisos: list[str] = field(default_factory=list)
    eg: Diagramas | None = None   # elásticos (serviço); None = iguais a dg e qs (δ = 1)
    eqs: list[Diagramas] | None = None
    delta: float = 1.0            # redistribuição dos momentos dos apoios (14.6.4.3)
    t_apoio: float = 0.0          # cm, largura do apoio da seção do Mk (arredondamento)
    arredondar: bool = False      # ΔM = R·t/8 sobre o apoio (14.6.3)
    carregados: list[int] = field(default_factory=list)   # tramos com q na seção do Mk
    m_minimo: float = 0.0         # tf·m, momento positivo com engaste nos apoios internos

    # ---- dados do tramo da seção
    @property
    def n(self) -> int:
        return self.modelo.n

    @property
    def vao(self) -> float:
        return self.modelo.tramos[self.k].vao

    @property
    def esquema(self) -> str:
        return self.modelo.esquema(self.k)

    @property
    def g(self) -> float:
        return self.modelo.tramos[self.k].g

    @property
    def q(self) -> float:
        return self.modelo.tramos[self.k].q

    @property
    def pontuais(self) -> list[Pontual]:
        return self.modelo.pontuais

    @property
    def faixa(self) -> tuple[int, int]:
        return self.dg.faixas[self.k]

    @property
    def x0(self) -> float:
        return self.modelo.nos[self.k]

    # ---- combinação da seção: g + q nos tramos que a agravam
    def _soma_casos(self, lista: list[Diagramas], quais: list[int]) -> Diagramas:
        tot = self.dg.vezes(0.0)
        for i in quais:
            tot = tot + lista[i]
        return tot

    @property
    def dq(self) -> Diagramas:
        return self._soma_casos(self.qs, self.carregados)

    @property
    def elasticos(self) -> tuple[Diagramas, Diagramas]:
        return self.eg or self.dg, self._soma_casos(self.eqs or self.qs, self.carregados)

    @property
    def x(self) -> list[float]:
        return self.dg.x

    def m_total(self) -> list[float]:
        return _soma(self.dg.m, self.dq.m)

    # ---- envoltórias (ELU)
    def _envoltoria(self, attr: str, maximo: bool) -> list[float]:
        base = getattr(self.dg, attr)[:]
        casos = (self.qs if self.alternar
                 else [self._soma_casos(self.qs, list(range(self.n)))])
        for d in casos:
            for i, val in enumerate(getattr(d, attr)):
                if (val > 0) == maximo:
                    base[i] += val
        return base

    def m_max(self) -> list[float]:
        return self._envoltoria("m", True)

    def m_min(self) -> list[float]:
        return self._envoltoria("m", False)

    def v_max(self) -> list[float]:
        return self._envoltoria("v", True)

    def v_min(self) -> list[float]:
        return self._envoltoria("v", False)

    # ---- a seção do Mk
    @property
    def x_sec(self) -> float:
        return self.x[self.i_sec]

    @property
    def mg(self) -> float:
        return self.dg.m[self.i_sec]

    @property
    def mq(self) -> float:
        return self.dq.m[self.i_sec]

    @property
    def minimo_governa(self) -> bool:
        """O positivo com engaste nos apoios internos (14.6.7.1) passa o da viga contínua."""
        return self.secao == VAO and self.m_minimo > self.mg + self.mq + 1e-9

    def _parcela_g(self) -> float:
        t = self.modelo.tramos[self.k]
        return t.g / (t.g + t.q) if t.g + t.q else 1.0

    @property
    def mg_els(self) -> float:
        """Mg de serviço: elástico; com o mínimo da 14.6.7.1, a parcela g do tramo dele."""
        if self.minimo_governa:
            return self.m_minimo * self._parcela_g()
        return self.elasticos[0].m[self.i_sec]

    @property
    def mq_els(self) -> float:
        if self.minimo_governa:
            return self.m_minimo * (1.0 - self._parcela_g())
        return self.elasticos[1].m[self.i_sec]

    @property
    def no_sec(self) -> int:
        """Nó (apoio) mais próximo da seção do Mk."""
        return self.k if self.x_sec < self.x0 + self.vao / 2 else self.k + 1

    @property
    def reacao_sec(self) -> float:
        """Reação total no apoio da seção do Mk (tf)."""
        return (self.dg + self.dq).reacoes[self.no_sec]

    @property
    def delta_m(self) -> float:
        """Arredondamento sobre o apoio, ΔM = R·t/8 (tf·m), só na seção do apoio."""
        if not self.arredondar or self.secao != APOIO:
            return 0.0
        return abs(self.reacao_sec) * self.t_apoio / 100.0 / 8.0

    @property
    def mk(self) -> float:
        """Mk do ELU: com a redistribuição e, no apoio, o arredondamento (módulo reduzido); no
        vão, nunca menor que o momento com engaste perfeito nos apoios internos (14.6.7.1)."""
        m = self.mg + self.mq
        if self.secao == APOIO:
            return m + self.delta_m
        return max(m, self.m_minimo)

    @property
    def vk(self) -> float:
        """Maior |V| do tramo pela envoltória (no eixo do apoio, a favor da segurança)."""
        a, b = self.faixa
        return max(max(abs(v) for v in self.v_max()[a:b + 1]),
                   max(abs(v) for v in self.v_min()[a:b + 1]))

    # ---- extremidades do tramo da seção (combinação da seção)
    @property
    def ra(self) -> float:
        return (self.dg + self.dq).reacoes[self.k]

    @property
    def rb(self) -> float:
        return (self.dg + self.dq).reacoes[self.k + 1]

    @property
    def ma(self) -> float:
        return self.m_total()[self.faixa[0]]

    @property
    def mb(self) -> float:
        return self.m_total()[self.faixa[1]]


def secoes_possiveis(esquema: str) -> list[str]:
    """Seções de onde Mk pode sair: só o vão no biapoiado, só o apoio no balanço."""
    return {"biapoiado": [VAO], "balanco": [APOIO]}.get(esquema, [VAO, APOIO])


def _validar(m: Modelo) -> None:
    if not m.tramos:
        raise ErroCargas("Informe pelo menos um tramo.")
    for i, t in enumerate(m.tramos, 1):
        if t.vao <= 0:
            raise ErroCargas(f"Informe o vão do tramo {i}.")
    if m.n == 1 and LIVRE in m.ext and SIMPLES in m.ext:
        raise ErroCargas("A viga é instável (hipostática): um balanço isolado precisa de "
                         "engaste ou pilar no outro lado.")
    if m.ext == (LIVRE, LIVRE) and m.n < 3:
        raise ErroCargas("A viga é instável (hipostática): com as duas pontas livres são "
                         "precisos pelo menos três tramos (dois apoios).")
    L = m.comprimento
    for c in m.pontuais:
        if not -_TOL <= c.x <= L + _TOL:
            raise ErroCargas(f"A carga pontual de {c.p:g} tf em x = {c.x:g} m está fora da "
                             f"viga (0 a {L:g} m).")
        if c.tipo not in TIPOS:
            raise ErroCargas(f"Tipo de carga desconhecido: {c.tipo}.")
    for d in m.distribuidas:
        if not (-_TOL <= d.x1 < d.x2 <= L + _TOL):
            raise ErroCargas(f"A carga distribuída de x = {d.x1:g} a {d.x2:g} m deve ficar "
                             f"dentro da viga (0 a {L:g} m), com x1 < x2.")
        if d.tipo not in TIPOS:
            raise ErroCargas(f"Tipo de carga desconhecido: {d.tipo}.")


def _casos(m: Modelo) -> tuple[Diagramas, list[Diagramas]]:
    """Caso das cargas permanentes e um caso de carga variável por tramo (elásticos)."""
    cg = _por_tramo(m, [c for c in m.pontuais if c.tipo == G],
                    [d for d in m.distribuidas if d.tipo == G], [t.g for t in m.tramos])
    cq = _por_tramo(m, [c for c in m.pontuais if c.tipo == Q],
                    [d for d in m.distribuidas if d.tipo == Q], [t.q for t in m.tramos])
    cqs = []
    for k in range(m.n):
        cs = [_Cargas() for _ in range(m.n)]
        cs[k] = cq[k]
        cqs.append(cs)
    pontos = max(160, PONTOS // m.n)
    todas = [cg, cq]
    return _caso(m, cg, todas, pontos), [_caso(m, cs, todas, pontos) for cs in cqs]


def _trecho(m: Modelo, k: int) -> Modelo:
    """O tramo k sozinho, com engaste perfeito nos apoios internos e g + q em tudo."""
    nos = m.nos
    a, b = nos[k], nos[k + 1]
    t = m.tramos[k]
    ext = (m.ext[0] if k == 0 else ENGASTE, m.ext[1] if k == m.n - 1 else ENGASTE)
    pil = (m.pilares[0] if k == 0 else None, m.pilares[1] if k == m.n - 1 else None)

    def w(d: Distribuida, x: float) -> float:
        return d.w1 + (d.w2 - d.w1) * (x - d.x1) / (d.x2 - d.x1)

    distr = []
    for d in m.distribuidas:
        x1, x2 = max(d.x1, a), min(d.x2, b)
        if x2 - x1 > _TOL:
            distr.append(Distribuida(x1 - a, x2 - a, w(d, x1), w(d, x2)))
    pont = [Pontual(c.x - a, c.p) for c in m.pontuais if a - _TOL <= c.x <= b + _TOL]
    return Modelo([Tramo(t.vao, t.g + t.q)], ext, pont, distr, pil, m.i_viga)


def momento_engastado(m: Modelo, k: int) -> float:
    """Maior momento positivo do tramo k com engaste perfeito nos apoios internos (14.6.7.1),
    com g e q de todo o tramo; 0 na viga de um tramo e no balanço."""
    if m.n == 1 or m.balanco(k):
        return 0.0
    g, _ = _casos(_trecho(m, k))
    return max(0.0, max(g.m))


def calcular_viga(m: Modelo, k: int = 0, secao: str = VAO, delta: float = 1.0,
                  arredondar: bool = False, alternar: bool = True,
                  larguras: list[float] | None = None, no: int | None = None) -> Esforcos:
    """Esforços da viga com a seção do Mk no tramo k (0 = primeiro): a redistribuição δ dos
    momentos dos apoios, a carga variável alternada nos tramos e o arredondamento sobre o apoio
    (larguras dos apoios em cm, uma por nó). Na seção do apoio, `no` (k ou k + 1) fixa o apoio
    do tramo; sem ele, vale o de maior momento negativo."""
    if not 0.0 < delta <= 1.0:
        raise ErroCargas("O coeficiente de redistribuição δ fica entre 0 e 1.")
    _validar(m)
    if not 0 <= k < m.n:
        raise ErroCargas(f"O tramo do Mk deve ficar entre 1 e {m.n}.")
    eg, eqs = _casos(m)
    hiper = any(m.redistribuivel(j) for j in range(m.n + 1))
    delta = delta if hiper else 1.0                    # isostático: nada a redistribuir
    r = Esforcos(m, redistribuir(eg, m, delta), [redistribuir(d, m, delta) for d in eqs], k,
                 alternar and m.n > 1, delta=delta,
                 arredondar=arredondar and m.esquema(k) != "biapoiado")
    if delta < 1.0:
        r.eg, r.eqs = eg, eqs
    possiveis = secoes_possiveis(m.esquema(k))
    r.secao = secao if secao in possiveis else possiveis[0]
    a, b = r.faixa
    faixa = range(a, b + 1)
    todos = list(range(m.n))
    if r.secao == VAO:
        env = r.m_max()
        r.i_sec = max(faixa, key=env.__getitem__)
        r.m_minimo = momento_engastado(m, k)
        if env[r.i_sec] <= 0 and r.m_minimo <= 0:
            raise ErroCargas("As cargas não dão momento positivo no vão.")
        r.carregados = ([i for i in todos if r.qs[i].m[r.i_sec] > 0] if r.alternar
                        else todos)
        if r.minimo_governa:
            r.avisos.append(f"O momento positivo do vão com engaste perfeito nos apoios "
                            f"internos ({_br(r.m_minimo)} tf·m) é maior que o da viga contínua "
                            f"({_br(r.mg + r.mq)} tf·m) e foi adotado como Mk (14.6.7.1).")
    else:
        env = r.m_min()
        if no in (k, k + 1):
            r.i_sec = a if no == k else b
        else:
            r.i_sec = min(faixa, key=env.__getitem__)
        if env[r.i_sec] >= 0:
            raise ErroCargas("As cargas não dão momento negativo no apoio.")
        r.carregados = ([i for i in todos if r.qs[i].m[r.i_sec] < 0] if r.alternar
                        else todos)
    if secao not in possiveis:
        r.avisos.append(f"Neste tramo o Mk sai da seção: {SECOES[r.secao].lower()}.")
    if larguras:
        r.t_apoio = larguras[min(r.no_sec, len(larguras) - 1)]
    return r


def _interp(xs: list[float], ys: list[float], x: float, direita: bool = False) -> float:
    """Valor em x por interpolação linear; numa descontinuidade, o lado esquerdo ou o direito."""
    if direita:
        for i in range(len(xs) - 1, 0, -1):
            if xs[i - 1] <= x + _TOL:
                if xs[i - 1] >= x - _TOL or xs[i] - xs[i - 1] <= _TOL:
                    return ys[i - 1]
                t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
                return ys[i - 1] + t * (ys[i] - ys[i - 1])
        return ys[0]
    for i in range(1, len(xs)):
        if xs[i] >= x - _TOL:
            if xs[i] - xs[i - 1] <= _TOL:
                return ys[i]
            t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + t * (ys[i] - ys[i - 1])
    return ys[-1]


# ---------------------------------------------------------------- viga de um tramo


EXT_ESQUEMA = {"biapoiado": (SIMPLES, SIMPLES), "uma_extremidade": (ENGASTE, SIMPLES),
               "duas_extremidades": (ENGASTE, ENGASTE), "balanco": (ENGASTE, LIVRE)}


def modelo_tramo(vao: float, esquema: str, g: float, q: float,
                 pontuais: list[Pontual]) -> Modelo:
    if esquema not in EXT_ESQUEMA:
        raise ErroCargas(f"Tramo desconhecido: {esquema}.")
    return Modelo([Tramo(vao, g, q)], EXT_ESQUEMA[esquema], list(pontuais))


def diagramas(vao: float, esquema: str, w: float, pontuais: list[Pontual]) -> Diagramas:
    """Esforços de uma carga uniforme w e das pontuais num tramo isolado."""
    m = modelo_tramo(vao, esquema, w, 0.0, pontuais)
    _validar(m)
    return _casos(m)[0]


def calcular(vao: float, esquema: str, g: float, q: float, pontuais: list[Pontual],
             secao: str = VAO, delta: float = 1.0, t_apoios: tuple[float, float] = (0.0, 0.0),
             arredondar: bool = False) -> Esforcos:
    """Esforços de um tramo isolado (a vinculação de parametros.TRAMOS)."""
    if vao <= 0:
        raise ErroCargas("Informe o vão ℓ da viga.")
    m = modelo_tramo(vao, esquema, g, q, pontuais)
    return calcular_viga(m, 0, secao, delta, arredondar, True, list(t_apoios))


# ---------------------------------------------------------------- flecha


def deformada(x: list[float], m: list[float], y0: float = 0.0, y1: float = 0.0
              ) -> list[float]:
    """Deslocamento vertical (para baixo positivo) de EI·y'' = M com EI = 1, em tf·m³, num
    tramo com os deslocamentos das extremidades y0 e y1 (para cima, do método dos
    deslocamentos): dividir pela rigidez dá a flecha. Integração pelos trapézios."""
    teta, y = [0.0], [0.0]
    for i in range(1, len(x)):
        h = x[i] - x[i - 1]
        teta.append(teta[-1] + h * (m[i] + m[i - 1]) / 2.0)
        y.append(y[-1] + h * (teta[i] + teta[i - 1]) / 2.0)
    c1 = (y1 - y0 - y[-1]) / (x[-1] - x[0])
    return [-(yi + y0 + c1 * (xi - x[0])) for yi, xi in zip(y, x)]


GRAVIDADE = 9.81                  # m/s²

