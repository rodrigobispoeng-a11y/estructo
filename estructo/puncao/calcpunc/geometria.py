"""Geometria dos contornos críticos da punção (NBR 6118:2026, 19.5).

Cada contorno é uma sequência de segmentos e arcos de circunferência, no sistema do pilar: origem
no centro do pilar, x na direção de b e y na direção de h, em cm. Perímetro, centroide e o módulo
de resistência plástica Wp = ∫|e| dℓ (19.5.2.2) são calculados de forma exata, sem
discretização, o que vale igualmente para os contornos reduzidos de borda e canto e para os
contornos com trechos retirados por aberturas.

Pilar em L (D29 a D37): origem no CG da seção, b e h com as dimensões totais bx e hy. C′ e C″ são
paralelos ao polígono circunscrito (o fecho convexo, 19.5.2.6), pelo montador poligonal genérico
contorno_poligonal; as linhas de armadura seguem a face real (contorno_secao).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import parametros as pm

EPS = 1e-9
DOIS_PI = 2.0 * math.pi


# ---------------------------------------------------------------- peças


@dataclass(frozen=True)
class Segmento:
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def comprimento(self) -> float:
        return math.hypot(self.x1 - self.x0, self.y1 - self.y0)

    def ponto(self, t: float) -> tuple[float, float]:
        return self.x0 + t * (self.x1 - self.x0), self.y0 + t * (self.y1 - self.y0)

    def trecho(self, t0: float, t1: float) -> "Segmento":
        return Segmento(*self.ponto(t0), *self.ponto(t1))

    def momentos(self) -> tuple[float, float]:
        """(∫x dℓ, ∫y dℓ)."""
        c = self.comprimento
        return c * (self.x0 + self.x1) / 2.0, c * (self.y0 + self.y1) / 2.0

    def integral_abs(self, eixo: str, c: float) -> float:
        """∫|coordenada − c| dℓ, coordenada = x ou y."""
        comp = self.comprimento
        if comp < EPS:
            return 0.0
        fa, fb = ((self.x0, self.x1) if eixo == "x" else (self.y0, self.y1))
        fa, fb = fa - c, fb - c
        if fa * fb >= 0.0:
            return comp * abs(fa + fb) / 2.0
        t = fa / (fa - fb)
        return comp * (t * abs(fa) + (1.0 - t) * abs(fb)) / 2.0


@dataclass(frozen=True)
class Arco:
    """Arco de centro (cx, cy) e raio r, de t0 a t1 (radianos, t1 > t0, sentido anti-horário)."""
    cx: float
    cy: float
    r: float
    t0: float
    t1: float

    @property
    def comprimento(self) -> float:
        return self.r * (self.t1 - self.t0)

    def ponto(self, t: float) -> tuple[float, float]:
        a = self.t0 + t * (self.t1 - self.t0)
        return self.cx + self.r * math.cos(a), self.cy + self.r * math.sin(a)

    def trecho(self, t0: float, t1: float) -> "Arco":
        d = self.t1 - self.t0
        return Arco(self.cx, self.cy, self.r, self.t0 + t0 * d, self.t0 + t1 * d)

    def momentos(self) -> tuple[float, float]:
        r, a, b = self.r, self.t0, self.t1
        return (r * (self.cx * (b - a) + r * (math.sin(b) - math.sin(a))),
                r * (self.cy * (b - a) - r * (math.cos(b) - math.cos(a))))

    def integral_abs(self, eixo: str, c: float) -> float:
        """∫|coordenada − c| dℓ, com a integral dividida nas raízes do integrando."""
        r = self.r
        if r < EPS or self.t1 - self.t0 < EPS:
            return 0.0
        desloc = (self.cx if eixo == "x" else self.cy) - c
        v = -desloc / r
        raizes = []
        if abs(v) <= 1.0:
            base = ((math.acos(v), -math.acos(v)) if eixo == "x"
                    else (math.asin(v), math.pi - math.asin(v)))
            for b0 in base:
                k = math.ceil((self.t0 - b0) / DOIS_PI)
                ang = b0 + k * DOIS_PI
                while ang < self.t1:
                    if ang > self.t0:
                        raizes.append(ang)
                    ang += DOIS_PI

        def primitiva(a: float) -> float:
            if eixo == "x":
                return r * (desloc * a + r * math.sin(a))
            return r * (desloc * a - r * math.cos(a))

        pontos = [self.t0, *sorted(raizes), self.t1]
        return sum(abs(primitiva(b) - primitiva(a)) for a, b in zip(pontos, pontos[1:]))


Peca = Segmento | Arco


# ---------------------------------------------------------------- contorno


@dataclass
class Contorno:
    pecas: list[Peca] = field(default_factory=list)

    @property
    def comprimento(self) -> float:
        return sum(p.comprimento for p in self.pecas)

    @property
    def centroide(self) -> tuple[float, float]:
        comp = self.comprimento
        if comp < EPS:
            return 0.0, 0.0
        mx = sum(p.momentos()[0] for p in self.pecas)
        my = sum(p.momentos()[1] for p in self.pecas)
        return mx / comp, my / comp

    def wp(self, eixo: str, c: float = 0.0) -> float:
        """Wp = ∫|e| dℓ, com e medido na direção `eixo` a partir da reta coordenada = c."""
        return sum(p.integral_abs(eixo, c) for p in self.pecas)


# ---------------------------------------------------------------- contornos do pilar


def _dentro(x: float, y: float, b: float, h: float, livres: frozenset[str]) -> bool:
    """O ponto está na laje (as bordas livres passam pelas faces do pilar)?"""
    return not ((pm.ESQUERDA in livres and x < -b / 2 + EPS)
                or (pm.DIREITA in livres and x > b / 2 - EPS)
                or (pm.INFERIOR in livres and y < -h / 2 + EPS)
                or (pm.SUPERIOR in livres and y > h / 2 - EPS))


def _recortar(seg: Segmento, eixo: str, minimo: float, maximo: float) -> Segmento | None:
    """Parte do segmento com minimo ≤ coordenada ≤ maximo."""
    a, b = (seg.x0, seg.x1) if eixo == "x" else (seg.y0, seg.y1)
    if abs(b - a) < EPS:
        return seg if minimo - EPS <= a <= maximo + EPS else None
    t_lo, t_hi = sorted(((minimo - a) / (b - a), (maximo - a) / (b - a)))
    t0, t1 = max(0.0, t_lo), min(1.0, t_hi)
    return seg.trecho(t0, t1) if t1 - t0 > EPS else None


def contorno_retangular(b: float, h: float, r: float, livres: frozenset[str] = frozenset(),
                        reducao: dict[str, float] | None = None) -> Contorno:
    """Contorno a distância r das faces de um pilar b × h, com cantos arredondados de raio r
    (r = 0 é o contorno C; r = 2d, o C′). Os trechos além das bordas livres são excluídos, de
    modo que os trechos perpendiculares a uma borda livre vão até ela (perímetro u completo).

    `reducao` dá, para cada borda livre, o comprimento a dos trechos perpendiculares a ela,
    medido a partir da face interna do pilar: é o perímetro crítico reduzido u* das Figs. 19.3 e
    19.4 (a = mín(1,5d; 0,5C1))."""
    bx, hy = b / 2.0, h / 2.0
    pi2 = math.pi / 2.0
    pecas: list[Peca] = [
        Segmento(-bx, -hy - r, bx, -hy - r),
        Arco(bx, -hy, r, -pi2, 0.0),
        Segmento(bx + r, -hy, bx + r, hy),
        Arco(bx, hy, r, 0.0, pi2),
        Segmento(bx, hy + r, -bx, hy + r),
        Arco(-bx, hy, r, pi2, math.pi),
        Segmento(-bx - r, hy, -bx - r, -hy),
        Arco(-bx, -hy, r, math.pi, 3.0 * pi2),
    ]
    pecas = [p for p in pecas if p.comprimento > EPS and _dentro(*p.ponto(0.5), b, h, livres)]
    if reducao:
        limites = {"x": [-math.inf, math.inf], "y": [-math.inf, math.inf]}
        for lado, a in reducao.items():
            if lado == pm.ESQUERDA:
                limites["x"][0] = bx - a
            elif lado == pm.DIREITA:
                limites["x"][1] = -bx + a
            elif lado == pm.INFERIOR:
                limites["y"][0] = hy - a
            elif lado == pm.SUPERIOR:
                limites["y"][1] = -hy + a
        recortadas = []
        for p in pecas:
            if isinstance(p, Segmento):
                for eixo, (lo, hi) in limites.items():
                    p = _recortar(p, eixo, lo, hi) if p is not None else None
            if p is not None:
                recortadas.append(p)
        pecas = recortadas
    return Contorno(pecas)


PASSO_CORTE = 2.0                        # cm, da procura dos cortes de `cortar_no_bordo`


def cortar_no_bordo(contorno: Contorno, laje: list[Ponto], b: float, h: float, teto: float = math.inf,
                    vazios: tuple = ()) -> Contorno:
    """Estructo SE.4c (D-2815): as partes do contorno dentro da laje e longe de cada bordo pelo menos a meia dimensão do pilar b × h
    perpendicular a ele, até o máximo de `teto` (D-2736). `laje`: os vértices do contorno dela, no sistema do pilar, com qualquer
    forma; `vazios`: os dos vazios cercados por lajes, com a mesma regra."""
    lados = []
    for (xa, ya), (xb, yb) in (ab for anel in (laje, *vazios) for ab in zip(anel, [*anel[1:], anel[0]])):
        comp = math.hypot(xb - xa, yb - ya)
        if comp > EPS:
            ux, uy = (xb - xa) / comp, (yb - ya) / comp
            lados.append((xa, ya, ux, uy, comp, min((abs(uy) * b + abs(ux) * h) / 2.0, teto)))

    def fica(p: Peca, t: float) -> bool:
        x, y = p.ponto(t)
        dentro = False
        for xa, ya, ux, uy, comp, recuo in lados:
            ao_longo, fora = (x - xa) * ux + (y - ya) * uy, (y - ya) * ux - (x - xa) * uy
            if -EPS <= ao_longo <= comp + EPS and abs(fora) < recuo - 1e-6:
                return False
            yb = ya + comp * uy
            if (ya > y) != (yb > y) and x < xa + (y - ya) * ux / uy:
                dentro = not dentro
        return dentro

    pecas: list[Peca] = []
    for p in contorno.pecas:
        n = max(2, math.ceil(p.comprimento / PASSO_CORTE))
        ts = [(i + 0.5) / n for i in range(n)]              # nos meios: a ponta comum a duas peças pode estar sobre o corte
        estados = [fica(p, t) for t in ts]
        inicio = 0.0 if estados[0] else None
        for t0, t1, e0, e1 in zip(ts, ts[1:], estados, estados[1:]):
            if e0 == e1:
                continue
            for _ in range(40):
                meio = (t0 + t1) / 2.0
                t0, t1 = (meio, t1) if fica(p, meio) == e0 else (t0, meio)
            if e1:
                inicio = t1
            else:
                pecas.append(p.trecho(inicio, t0))
                inicio = None
        if inicio is not None:
            pecas.append(p.trecho(inicio, 1.0))
    return Contorno(pecas)


def distancia_ao_bordo(laje: list[Ponto], lado: str, vazios: tuple = ()) -> float | None:
    """Coordenada (cm, do centro do pilar) do primeiro bordo da laje ou de um vazio na direção de `lado`; None se não houver."""
    eixo = 0 if lado in (pm.ESQUERDA, pm.DIREITA) else 1
    sinal = -1.0 if lado in (pm.ESQUERDA, pm.INFERIOR) else 1.0
    achados = []
    for anel in (laje, *vazios):
        for a, b in zip(anel, [*anel[1:], anel[0]]):
            va, vb = a[1 - eixo], b[1 - eixo]
            if (va > 0.0) != (vb > 0.0):
                c = a[eixo] - va * (b[eixo] - a[eixo]) / (vb - va)
                if c * sinal > EPS:
                    achados.append(c)
    return min(achados, key=abs) if achados else None


def contorno_circular(diametro: float, r: float) -> Contorno:
    """Contorno a distância r de um pilar circular (interno)."""
    return Contorno([Arco(0.0, 0.0, diametro / 2.0 + r, 0.0, DOIS_PI)])


def reducao_borda(b: float, h: float, livres: frozenset[str], d: float) -> dict[str, float]:
    """a = mín(1,5d; 0,5C1) para cada borda livre, C1 = lado do pilar perpendicular a ela."""
    c1 = {pm.ESQUERDA: b, pm.DIREITA: b, pm.INFERIOR: h, pm.SUPERIOR: h}
    return {lado: min(1.5 * d, 0.5 * c1[lado]) for lado in livres}


# ---------------------------------------------------------------- pilar em L (seção 12, D29 a D37)

# orientação do L pela posição da reentrância (o canto vazio do retângulo envolvente)
ORIENTACOES = ("NE", "NO", "SO", "SE")
NOME_ORIENTACAO = {"NE": "reentrância a nordeste (acima, à direita)",
                   "NO": "reentrância a noroeste (acima, à esquerda)",
                   "SO": "reentrância a sudoeste (abaixo, à esquerda)",
                   "SE": "reentrância a sudeste (abaixo, à direita)"}
# espelhamentos (em x, em y) que levam o L de reentrância NE a cada orientação
_ESPELHO = {"NE": (1.0, 1.0), "NO": (-1.0, 1.0), "SO": (-1.0, -1.0), "SE": (1.0, -1.0)}

Ponto = tuple[float, float]


def _sem_colineares(pontos: list[Ponto]) -> list[Ponto]:
    """Polígono sem vértices repetidos nem colineares (L degenerado em retângulo)."""
    saida = list(pontos)
    mudou = True
    while mudou and len(saida) > 3:
        mudou = False
        for i in range(len(saida)):
            (xa, ya), (xb, yb), (xc, yc) = saida[i - 1], saida[i], saida[(i + 1) % len(saida)]
            if abs((xb - xa) * (yc - ya) - (yb - ya) * (xc - xa)) < EPS * (1.0 + abs(xc - xa)
                                                                          + abs(yc - ya)):
                saida.pop(i)
                mudou = True
                break
    return saida


def _a_partir_de_baixo(pontos: list[Ponto]) -> list[Ponto]:
    """Mesmo polígono começando pelo vértice mais baixo (e, entre eles, o mais à esquerda): o
    retângulo sai na mesma ordem de peças de contorno_retangular."""
    i = min(range(len(pontos)), key=lambda k: (round(pontos[k][1], 9), round(pontos[k][0], 9)))
    return pontos[i:] + pontos[:i]


@dataclass(frozen=True)
class SecaoL:
    """Seção em L (D29): bx e hy, dimensões totais (retângulo envolvente); tx, espessura da aba
    vertical (medida em x); ty, espessura da aba horizontal (medida em y); orientação pela posição
    da reentrância. Coordenadas no sistema do pilar, com origem no CG da seção (onde o pórtico
    aplica a reação e os momentos, e de onde partem as retas das aberturas, 19.5.2.6). Com
    tx = bx ou ty = hy o L é um retângulo (degenerado)."""
    bx: float
    hy: float
    tx: float
    ty: float
    orientacao: str = "NE"

    # ------------------------------------------------ no sistema local (reentrância NE, quina
    # externa na origem)

    @property
    def area(self) -> float:
        return self.bx * self.ty + self.tx * max(0.0, self.hy - self.ty)

    @property
    def cg_local(self) -> Ponto:
        """CG medido da quina externa (oposta à reentrância), ao longo das duas abas."""
        a1, a2 = self.bx * self.ty, self.tx * max(0.0, self.hy - self.ty)
        return ((a1 * self.bx / 2.0 + a2 * self.tx / 2.0) / (a1 + a2),
                (a1 * self.ty / 2.0 + a2 * (self.ty + self.hy) / 2.0) / (a1 + a2))

    @property
    def degenerada(self) -> bool:
        return self.tx >= self.bx - EPS or self.ty >= self.hy - EPS

    def _global(self, pontos: list[Ponto]) -> list[Ponto]:
        """Do sistema local ao do pilar: CG na origem, espelhado conforme a orientação, em
        sentido anti-horário e começando pelo vértice mais baixo."""
        sx, sy = _ESPELHO[self.orientacao]
        xg, yg = self.cg_local
        saida = [(sx * (x - xg) + 0.0, sy * (y - yg) + 0.0) for x, y in pontos]
        if sx * sy < 0.0:
            saida.reverse()
        return _a_partir_de_baixo(_sem_colineares(saida))

    # ------------------------------------------------ no sistema do pilar

    @property
    def vertices(self) -> list[Ponto]:
        """A seção real (6 vértices; 4 no L degenerado)."""
        bx, hy, tx, ty = self.bx, self.hy, min(self.tx, self.bx), min(self.ty, self.hy)
        return self._global([(0.0, 0.0), (bx, 0.0), (bx, ty), (tx, ty), (tx, hy), (0.0, hy)])

    @property
    def poligono(self) -> list[Ponto]:
        """Polígono circunscrito ao contorno C (19.5.2.6, Fig. 19.6): o pentágono com vértices
        nas 5 quinas convexas do L (o retângulo, no L degenerado)."""
        bx, hy, tx, ty = self.bx, self.hy, min(self.tx, self.bx), min(self.ty, self.hy)
        return self._global([(0.0, 0.0), (bx, 0.0), (bx, ty), (tx, hy), (0.0, hy)])

    @property
    def aresta_diagonal(self) -> int | None:
        """Índice, em `poligono`, da aresta que fecha a reentrância (None no L degenerado)."""
        v = self.poligono
        for i in range(len(v)):
            (x0, y0), (x1, y1) = v[i], v[(i + 1) % len(v)]
            if abs(x1 - x0) > EPS and abs(y1 - y0) > EPS:
                return i
        return None

    @property
    def triangulo_reentrancia(self) -> list[Ponto] | None:
        """A reentrância: o triângulo entre as faces reentrantes e a diagonal."""
        if self.degenerada:
            return None
        sx, sy = _ESPELHO[self.orientacao]
        xg, yg = self.cg_local
        pts = [(self.tx, self.ty), (self.bx, self.ty), (self.tx, self.hy)]
        return [(sx * (x - xg), sy * (y - yg)) for x, y in pts]

    @property
    def profundidade_reentrancia(self) -> float:
        """Distância da quina reentrante à diagonal do polígono circunscrito (D35)."""
        if self.degenerada:
            return 0.0
        a, b = self.bx - self.tx, self.hy - self.ty
        return a * b / math.hypot(a, b)

    @property
    def caixa(self) -> tuple[float, float, float, float]:
        """Retângulo envolvente: xmin, xmax, ymin, ymax."""
        xs = [x for x, _ in self.vertices]
        ys = [y for _, y in self.vertices]
        return min(xs), max(xs), min(ys), max(ys)

    @property
    def retangulos(self) -> list[tuple[float, float, float, float]]:
        """A seção como união de retângulos (xc, yc, largura, altura): a aba horizontal inteira
        e o resto da aba vertical (aberturas, D36)."""
        sx, sy = _ESPELHO[self.orientacao]
        xg, yg = self.cg_local
        tx, ty = min(self.tx, self.bx), min(self.ty, self.hy)
        saida = [(sx * (self.bx / 2.0 - xg), sy * (ty / 2.0 - yg), self.bx, ty)]
        if self.hy - ty > EPS:
            saida.append((sx * (tx / 2.0 - xg), sy * ((ty + self.hy) / 2.0 - yg), tx,
                          self.hy - ty))
        return saida

    @property
    def faces_externas(self) -> frozenset[str]:
        """Lados do retângulo envolvente ocupados inteiros por uma face do L: os únicos em que
        pode passar uma borda livre nesta versão (D34). São os dois que formam a quina oposta à
        reentrância, e os outros dois também no L degenerado."""
        if self.degenerada:
            return frozenset((pm.ESQUERDA, pm.DIREITA, pm.INFERIOR, pm.SUPERIOR))
        sx, sy = _ESPELHO[self.orientacao]
        return frozenset((pm.ESQUERDA if sx > 0 else pm.DIREITA,
                          pm.INFERIOR if sy > 0 else pm.SUPERIOR))

    def faces(self) -> list[tuple[str, str | None, bool, float]]:
        """Faces reais do L: (nome, lado do envolvente ou None, vertical?, comprimento). As
        faces verticais são cruzadas pelas barras paralelas a x (colapso progressivo, D37)."""
        x0, x1, y0, y1 = self.caixa
        v = self.vertices
        saida = []
        for i in range(len(v)):
            (xa, ya), (xb, yb) = v[i], v[(i + 1) % len(v)]
            vertical = abs(xb - xa) < EPS
            comp = math.hypot(xb - xa, yb - ya)
            if vertical:
                lado = (pm.ESQUERDA if abs(xa - x0) < 1e-7 else
                        pm.DIREITA if abs(xa - x1) < 1e-7 else None)
                inteira = abs(comp - (y1 - y0)) < 1e-7
            else:
                lado = (pm.INFERIOR if abs(ya - y0) < 1e-7 else
                        pm.SUPERIOR if abs(ya - y1) < 1e-7 else None)
                inteira = abs(comp - (x1 - x0)) < 1e-7
            if lado is None:
                nome = f"reentrância ({'vertical' if vertical else 'horizontal'})"
            elif inteira:
                nome = lado
            else:
                nome, lado = f"{lado} (ponta da aba)", None
            saida.append((nome, lado, vertical, comp))
        return saida


    # ------------------------------------------------ interface comum com SecaoPoligonal (U e T)

    @property
    def arestas_reentrancia(self) -> frozenset[int]:
        """Índices, em `poligono`, das arestas que fecham reentrâncias (no L, a diagonal)."""
        i = self.aresta_diagonal
        return frozenset() if i is None else frozenset({i})

    @property
    def pecas_reentrancia(self) -> list[list[Ponto]]:
        """As reentrâncias em polígonos convexos (no L, o triângulo)."""
        t = self.triangulo_reentrancia
        return [t] if t else []

    @property
    def rotulo(self) -> str:
        return f"abas {_fmt(self.tx)}/{_fmt(self.ty)}"


def _fmt(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _envoltoria(pontos: list[Ponto]) -> list[Ponto]:
    """Envoltória convexa (cadeia monótona de Andrew), anti-horária, sem pontos colineares."""
    unicos: dict[Ponto, Ponto] = {}
    for x, y in pontos:
        unicos.setdefault((round(x, 9), round(y, 9)), (x, y))
    pts = [unicos[k] for k in sorted(unicos)]

    def cruz(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    baixo: list[Ponto] = []
    for q in pts:
        while len(baixo) >= 2 and cruz(baixo[-2], baixo[-1], q) <= 1e-9:
            baixo.pop()
        baixo.append(q)
    cima: list[Ponto] = []
    for q in reversed(pts):
        while len(cima) >= 2 and cruz(cima[-2], cima[-1], q) <= 1e-9:
            cima.pop()
        cima.append(q)
    return baixo[:-1] + cima[:-1]


def _area_assinada(v: list[Ponto]) -> float:
    return 0.5 * sum(v[i][0] * v[(i + 1) % len(v)][1] - v[(i + 1) % len(v)][0] * v[i][1]
                     for i in range(len(v)))


def _triangular(v: list[Ponto]) -> list[list[Ponto]]:
    """Polígono simples anti-horário em triângulos (corte de orelhas)."""
    resto = list(v)
    saida = []

    def cruz(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def dentro(q, a, b, c):
        return (cruz(a, b, q) > 1e-9 and cruz(b, c, q) > 1e-9 and cruz(c, a, q) > 1e-9)

    guarda = 0
    while len(resto) > 3 and guarda < 10000:
        guarda += 1
        n = len(resto)
        for i in range(n):
            a, b, c = resto[i - 1], resto[i], resto[(i + 1) % n]
            if cruz(a, b, c) <= 1e-9:
                if abs(cruz(a, b, c)) <= 1e-9:      # colinear: sai sem triângulo
                    resto.pop(i)
                    break
                continue
            if any(dentro(q, a, b, c) for q in resto if q not in (a, b, c)):
                continue
            saida.append([a, b, c])
            resto.pop(i)
            break
        else:
            break
    if len(resto) == 3 and abs(_area_assinada(resto)) > 1e-9:
        saida.append(resto)
    return saida


@dataclass(frozen=True)
class SecaoPoligonal:
    """Seção ortogonal de várias reentrâncias (pilar em U ou em T, P.6d8, D-493): os vértices da
    seção real em qualquer origem (cm, no sistema do pilar); a classe leva a origem ao CG da seção
    (onde o pórtico aplica a reação e os momentos, como no L, D29). Mesma interface da SecaoL: o
    polígono circunscrito ao contorno C é a envoltória convexa (NBR 6118:2023, 19.5.2.6, Fig. 19.6),
    com cada reentrância fechada por uma aresta dele."""
    entrada: tuple[Ponto, ...]
    forma: str = "U"

    @property
    def area(self) -> float:
        return abs(_area_assinada(list(self.entrada)))

    @property
    def cg_entrada(self) -> Ponto:
        """CG da seção no sistema da entrada (fórmula do polígono, área com sinal)."""
        v = list(self.entrada)
        a = _area_assinada(v)
        cx = sum((v[i][0] + v[(i + 1) % len(v)][0])
                 * (v[i][0] * v[(i + 1) % len(v)][1] - v[(i + 1) % len(v)][0] * v[i][1])
                 for i in range(len(v))) / (6.0 * a)
        cy = sum((v[i][1] + v[(i + 1) % len(v)][1])
                 * (v[i][0] * v[(i + 1) % len(v)][1] - v[(i + 1) % len(v)][0] * v[i][1])
                 for i in range(len(v))) / (6.0 * a)
        return cx, cy

    @property
    def vertices(self) -> list[Ponto]:
        """A seção real, anti-horária, origem no CG, começando pelo vértice mais baixo."""
        xg, yg = self.cg_entrada
        v = [(x - xg + 0.0, y - yg + 0.0) for x, y in self.entrada]
        if _area_assinada(v) < 0.0:
            v.reverse()
        return _a_partir_de_baixo(_sem_colineares(v))

    @property
    def degenerada(self) -> bool:
        return len(self.vertices) <= 4

    @property
    def poligono(self) -> list[Ponto]:
        """Polígono circunscrito (envoltória convexa), com os vértices da seção que caem sobre as
        arestas dele mantidos: cada trecho entre dois vértices é ou uma face real ou uma aresta
        de reentrância (no U, a boca entre as pontas das abas)."""
        sec = self.vertices
        casco = _envoltoria(sec)
        saida: list[Ponto] = []
        for i in range(len(casco)):
            a, b = casco[i], casco[(i + 1) % len(casco)]
            vx, vy = b[0] - a[0], b[1] - a[1]
            comp2 = vx * vx + vy * vy
            sobre = []
            for q in sec:
                t = ((q[0] - a[0]) * vx + (q[1] - a[1]) * vy) / comp2
                if 1e-9 < t < 1.0 - 1e-9 and _dist_segmento(q[0], q[1], a, b) < 1e-7:
                    sobre.append((t, q))
            saida.append(a)
            saida += [q for _, q in sorted(sobre)]
        return _a_partir_de_baixo([(x + 0.0, y + 0.0) for x, y in saida])

    def _na_face(self, x: float, y: float) -> bool:
        v = self.vertices
        return min(_dist_segmento(x, y, v[k], v[(k + 1) % len(v)]) for k in range(len(v))) < 1e-7

    @property
    def arestas_reentrancia(self) -> frozenset[int]:
        v = self.poligono
        return frozenset(i for i in range(len(v))
                         if not self._na_face((v[i][0] + v[(i + 1) % len(v)][0]) / 2.0,
                                              (v[i][1] + v[(i + 1) % len(v)][1]) / 2.0))

    @property
    def aresta_diagonal(self) -> int | None:
        r = sorted(self.arestas_reentrancia)
        return r[0] if r else None

    def regioes_reentrancia(self) -> list[tuple[Ponto, Ponto, list[Ponto]]]:
        """(a, b, cadeia) de cada reentrância: a aresta a → b do polígono circunscrito e os
        vértices da seção entre elas (sentido anti-horário da seção, de a a b)."""
        sec, pol = self.vertices, self.poligono
        n = len(sec)

        def indice(q):
            return min(range(n), key=lambda k: math.dist(sec[k], q))

        saida = []
        for i in sorted(self.arestas_reentrancia):
            a, b = pol[i], pol[(i + 1) % len(pol)]
            ia, ib = indice(a), indice(b)
            cadeia, k = [], (ia + 1) % n
            while k != ib:
                cadeia.append(sec[k])
                k = (k + 1) % n
            saida.append((a, b, cadeia))
        return saida

    @property
    def pecas_reentrancia(self) -> list[list[Ponto]]:
        """As reentrâncias (entre a seção e o polígono circunscrito) em triângulos."""
        saida = []
        for a, b, cadeia in self.regioes_reentrancia():
            poli = [a] + cadeia + [b]
            if _area_assinada(poli) < 0.0:
                poli.reverse()
            saida += _triangular(poli)
        return saida

    @property
    def triangulo_reentrancia(self) -> list[Ponto] | None:
        p = self.pecas_reentrancia
        return p[0] if p else None

    @property
    def profundidade_reentrancia(self) -> float:
        """Maior distância de um vértice da seção à aresta do polígono circunscrito que fecha a
        reentrância dele (a medida da D35, no L a da quina à diagonal)."""
        prof = 0.0
        for a, b, cadeia in self.regioes_reentrancia():
            vx, vy = b[0] - a[0], b[1] - a[1]
            comp = math.hypot(vx, vy)
            for x, y in cadeia:
                prof = max(prof, abs((x - a[0]) * vy - (y - a[1]) * vx) / comp)
        return prof

    @property
    def caixa(self) -> tuple[float, float, float, float]:
        xs = [x for x, _ in self.vertices]
        ys = [y for _, y in self.vertices]
        return min(xs), max(xs), min(ys), max(ys)

    @property
    def retangulos(self) -> list[tuple[float, float, float, float]]:
        """A seção como união de retângulos (xc, yc, largura, altura), em faixas horizontais entre
        os níveis dos vértices (aberturas, D36)."""
        v = self.vertices
        n = len(v)
        ys = sorted(set(round(y, 9) for _, y in v))
        saida = []
        for ya, yb in zip(ys, ys[1:]):
            ym = (ya + yb) / 2.0
            xs = sorted(v[k][0] for k in range(n)
                        if abs(v[k][0] - v[(k + 1) % n][0]) < EPS
                        and min(v[k][1], v[(k + 1) % n][1]) < ym < max(v[k][1], v[(k + 1) % n][1]))
            for x0, x1 in zip(xs[0::2], xs[1::2]):
                saida.append(((x0 + x1) / 2.0, ym, x1 - x0, yb - ya))
        return saida

    @property
    def faces_externas(self) -> frozenset[str]:
        """Lados do retângulo envolvente ocupados inteiros por uma face real: os únicos em que pode
        passar uma borda livre (D34, como no L). No U, a alma e as abas que vão até o topo; no T,
        o topo da mesa."""
        return frozenset(lado for nome, lado, _, _ in self.faces() if lado is not None and nome == lado)

    def faces(self) -> list[tuple[str, str | None, bool, float]]:
        """Faces reais (nome, lado do envolvente ou None, vertical?, comprimento), como em
        SecaoL.faces; nomes repetidos (no U, as pontas das duas abas) ganham o lado do pilar em que
        ficam («superior (ponta da aba) à esquerda»)."""
        x0, x1, y0, y1 = self.caixa
        v = self.vertices
        saida = []
        for i in range(len(v)):
            (xa, ya), (xb, yb) = v[i], v[(i + 1) % len(v)]
            vertical = abs(xb - xa) < EPS
            comp = math.hypot(xb - xa, yb - ya)
            if vertical:
                lado = (pm.ESQUERDA if abs(xa - x0) < 1e-7 and yb < ya else
                        pm.DIREITA if abs(xa - x1) < 1e-7 and yb > ya else None)
                olha = pm.DIREITA if yb > ya else pm.ESQUERDA
                inteira = abs(comp - (y1 - y0)) < 1e-7
            else:
                lado = (pm.INFERIOR if abs(ya - y0) < 1e-7 and xb > xa else
                        pm.SUPERIOR if abs(ya - y1) < 1e-7 and xb < xa else None)
                olha = pm.INFERIOR if xb > xa else pm.SUPERIOR
                inteira = abs(comp - (x1 - x0)) < 1e-7
            if lado is None:
                nome = f"{olha} (reentrância)"
            elif inteira:
                nome = lado
            else:
                nome, lado = f"{lado} (ponta da aba)", None
            saida.append([nome, lado, vertical, comp, ((xa + xb) / 2.0, (ya + yb) / 2.0)])
        nomes = [s[0] for s in saida]
        for s in saida:
            if nomes.count(s[0]) > 1:
                mx, my = s[4]
                s[0] += ((" em cima" if my > 0.0 else " embaixo") if s[2]
                         else (" à direita" if mx > 0.0 else " à esquerda"))
        return [tuple(s[:4]) for s in saida]

    @property
    def rotulo(self) -> str:
        return f"em {self.forma}"


def contorno_poligonal(vertices: list[Ponto], r: float, livres: frozenset[str] = frozenset(),
                       d_reducao: float | None = None,
                       sem_arestas: frozenset[int] = frozenset()) -> Contorno:
    """Contorno a distância r de um polígono convexo (vértices em sentido anti-horário): cada
    aresta vira um segmento paralelo a ela, à distância r, e cada vértice, um arco de raio r com
    o ângulo externo do vértice (19.5.2.6, Fig. 19.6). Para 4 vértices em retângulo, é o
    contorno_retangular. As bordas livres passam pelos lados do retângulo envolvente do
    polígono, e os trechos além delas são excluídos.

    Com `d_reducao` = d, é o perímetro reduzido u* (Figs. 19.3 e 19.4, D34): cada segmento
    perpendicular a uma borda livre fica com a = mín(1,5d; 0,5·C1,local) a partir do arco, em
    que C1,local é o comprimento da face paralela a ele. `sem_arestas`: índices das arestas cujo
    segmento é retirado (o trecho em frente à reentrância, D35)."""
    n = len(vertices)
    normais = []
    for i in range(n):
        (x0, y0), (x1, y1) = vertices[i], vertices[(i + 1) % n]
        comp = math.hypot(x1 - x0, y1 - y0)
        normais.append(((y1 - y0) / comp + 0.0, -(x1 - x0) / comp + 0.0))   # sem −0,0
    pecas: list[Peca] = []
    for i in range(n):
        (x0, y0), (x1, y1) = vertices[i], vertices[(i + 1) % n]
        nx, ny = normais[i]
        if i not in sem_arestas:
            pecas.append(Segmento(x0 + r * nx, y0 + r * ny, x1 + r * nx, y1 + r * ny))
        mx, my = normais[(i + 1) % n]
        t0 = math.atan2(ny, nx)
        pecas.append(Arco(x1, y1, r, t0, t0 + math.atan2(nx * my - ny * mx, nx * mx + ny * my)))
    caixa = (min(x for x, _ in vertices), max(x for x, _ in vertices),
             min(y for _, y in vertices), max(y for _, y in vertices))
    pecas = [p for p in pecas if p.comprimento > EPS and _na_laje(*p.ponto(0.5), caixa, livres)]
    if d_reducao is not None and livres:
        pecas = [p for p in (_reduzir(p, caixa, livres, d_reducao) for p in pecas)
                 if p is not None]
    return Contorno(pecas)


def _na_laje(x: float, y: float, caixa: tuple[float, float, float, float],
             livres: frozenset[str]) -> bool:
    """O ponto está na laje? As bordas livres passam pelos lados do retângulo envolvente."""
    x0, x1, y0, y1 = caixa
    return not ((pm.ESQUERDA in livres and x < x0 + EPS)
                or (pm.DIREITA in livres and x > x1 - EPS)
                or (pm.INFERIOR in livres and y < y0 + EPS)
                or (pm.SUPERIOR in livres and y > y1 - EPS))


def _reduzir(p: Peca, caixa: tuple[float, float, float, float], livres: frozenset[str],
             d: float) -> Peca | None:
    """Segmento perpendicular a uma borda livre e encostado nela: só o comprimento
    a = mín(1,5d; 0,5·C1,local) a partir da outra ponta (a do arco)."""
    if not isinstance(p, Segmento):
        return p
    x0, x1, y0, y1 = caixa
    linhas = {pm.ESQUERDA: ("x", x0), pm.DIREITA: ("x", x1), pm.INFERIOR: ("y", y0),
              pm.SUPERIOR: ("y", y1)}
    for lado in livres:
        eixo, c = linhas[lado]
        a0, a1 = (p.x0, p.x1) if eixo == "x" else (p.y0, p.y1)
        b0, b1 = (p.y0, p.y1) if eixo == "x" else (p.x0, p.x1)
        if abs(b1 - b0) > 1e-7:                 # não é perpendicular à borda
            continue
        comp = p.comprimento
        a = min(1.5 * d, 0.5 * comp)
        if abs(a1 - c) < 1e-7:
            return p.trecho(0.0, a / comp)
        if abs(a0 - c) < 1e-7:
            return p.trecho(1.0 - a / comp, 1.0)
    return p


# ---------------------------------------------------------------- linhas de armadura no L (D37)


def _dist_segmento(x: float, y: float, a: Ponto, b: Ponto) -> float:
    (xa, ya), (xb, yb) = a, b
    vx, vy = xb - xa, yb - ya
    t = ((x - xa) * vx + (y - ya) * vy) / (vx * vx + vy * vy)
    t = max(0.0, min(1.0, t))
    return math.hypot(x - xa - t * vx, y - ya - t * vy)


def _cortes_seg_seg(p: Segmento, q: Segmento) -> list[float]:
    """Parâmetros de p em que ele cruza q."""
    rx, ry = p.x1 - p.x0, p.y1 - p.y0
    sx, sy = q.x1 - q.x0, q.y1 - q.y0
    den = rx * sy - ry * sx
    if abs(den) < EPS:
        return []
    qx, qy = q.x0 - p.x0, q.y0 - p.y0
    t, u = (qx * sy - qy * sx) / den, (qx * ry - qy * rx) / den
    return [t] if -EPS <= u <= 1.0 + EPS else []


def _no_arco(a: Arco, ang: float) -> float | None:
    """Parâmetro do ângulo `ang` no arco, ou None se fica fora dele."""
    k = math.ceil((a.t0 - ang) / DOIS_PI - 1e-12)
    ang += k * DOIS_PI
    if ang > a.t1 + 1e-12:
        return None
    return (ang - a.t0) / (a.t1 - a.t0)


def _cortes_seg_arco(p: Segmento, a: Arco) -> tuple[list[float], list[float]]:
    """Parâmetros de p e do arco em que eles se cruzam."""
    vx, vy = p.x1 - p.x0, p.y1 - p.y0
    fx, fy = p.x0 - a.cx, p.y0 - a.cy
    qa, qb, qc = vx * vx + vy * vy, 2.0 * (fx * vx + fy * vy), fx * fx + fy * fy - a.r * a.r
    disc = qb * qb - 4.0 * qa * qc
    if disc < 0.0 or qa < EPS:
        return [], []
    ts, us = [], []
    for t in {(-qb - math.sqrt(disc)) / (2.0 * qa), (-qb + math.sqrt(disc)) / (2.0 * qa)}:
        if -EPS <= t <= 1.0 + EPS:
            u = _no_arco(a, math.atan2(fy + t * vy, fx + t * vx))
            if u is not None:
                ts.append(t)
                us.append(u)
    return ts, us


def _cortes_arco_arco(a: Arco, b: Arco) -> tuple[list[float], list[float]]:
    dx, dy = b.cx - a.cx, b.cy - a.cy
    dist = math.hypot(dx, dy)
    if dist < EPS or dist > a.r + b.r or dist < abs(a.r - b.r):
        return [], []
    m = (a.r * a.r - b.r * b.r + dist * dist) / (2.0 * dist)
    h = math.sqrt(max(0.0, a.r * a.r - m * m))
    ta, tb = [], []
    for s in (1.0, -1.0):
        x = a.cx + (m * dx - s * h * dy) / dist
        y = a.cy + (m * dy + s * h * dx) / dist
        ua = _no_arco(a, math.atan2(y - a.cy, x - a.cx))
        ub = _no_arco(b, math.atan2(y - b.cy, x - b.cx))
        if ua is not None and ub is not None:
            ta.append(ua)
            tb.append(ub)
    return ta, tb


def contorno_secao(vertices: list[Ponto], s: float,
                   livres: frozenset[str] = frozenset()) -> Contorno:
    """Linha a distância s da face real de um polígono qualquer, como a linha k de armadura do
    pilar em L (D37: so + (k − 1)·sr da face real): segmentos paralelos às faces, arcos de raio s
    nas quinas convexas e canto vivo nas reentrantes (no L, sobre a bissetriz). Montada pelas
    peças da soma do polígono com o círculo de raio s: as peças cortadas umas pelas outras, sem
    os trechos a menos de s do polígono. As bordas livres passam pelo retângulo envolvente."""
    n = len(vertices)
    pecas: list[Peca] = []
    for i in range(n):
        (x0, y0), (x1, y1) = vertices[i], vertices[(i + 1) % n]
        (x2, y2) = vertices[(i + 2) % n]
        comp = math.hypot(x1 - x0, y1 - y0)
        nx, ny = (y1 - y0) / comp + 0.0, -(x1 - x0) / comp + 0.0
        pecas.append(Segmento(x0 + s * nx, y0 + s * ny, x1 + s * nx, y1 + s * ny))
        comp2 = math.hypot(x2 - x1, y2 - y1)
        mx, my = (y2 - y1) / comp2 + 0.0, -(x2 - x1) / comp2 + 0.0
        giro = math.atan2(nx * my - ny * mx, nx * mx + ny * my)
        if giro > EPS:                          # quina convexa
            t0 = math.atan2(ny, nx)
            pecas.append(Arco(x1, y1, s, t0, t0 + giro))
    cortes: list[set[float]] = [{0.0, 1.0} for _ in pecas]
    for i, p in enumerate(pecas):
        for j in range(i + 1, len(pecas)):
            q = pecas[j]
            if isinstance(p, Segmento) and isinstance(q, Segmento):
                tp = _cortes_seg_seg(p, q)
                tq = _cortes_seg_seg(q, p) if tp else []
            elif isinstance(p, Segmento):
                tp, tq = _cortes_seg_arco(p, q)
            elif isinstance(q, Segmento):
                tq, tp = _cortes_seg_arco(q, p)
            else:
                tp, tq = _cortes_arco_arco(p, q)
            cortes[i].update(t for t in tp if EPS < t < 1.0 - EPS)
            cortes[j].update(t for t in tq if EPS < t < 1.0 - EPS)

    def longe(x: float, y: float) -> bool:
        return min(_dist_segmento(x, y, vertices[k], vertices[(k + 1) % n])
                   for k in range(n)) >= s * (1.0 - 1e-7)

    caixa = (min(x for x, _ in vertices), max(x for x, _ in vertices),
             min(y for _, y in vertices), max(y for _, y in vertices))
    saida: list[Peca] = []
    for p, ts in zip(pecas, cortes):
        ts = sorted(ts)
        for t0, t1 in zip(ts, ts[1:]):
            if t1 - t0 < 1e-9:
                continue
            parte = p.trecho(t0, t1)
            if (parte.comprimento > EPS and longe(*parte.ponto(0.5))
                    and _na_laje(*parte.ponto(0.5), caixa, livres)):
                saida.append(parte)
    return Contorno(saida)


def _sobrepoem(a: list[Ponto], b: list[Ponto]) -> bool:
    """Dois polígonos convexos se sobrepõem com área (encostar não conta)? Eixos separadores."""
    for poli in (a, b):
        for i in range(len(poli)):
            (x0, y0), (x1, y1) = poli[i], poli[(i + 1) % len(poli)]
            ex, ey = y0 - y1, x1 - x0
            pa = [x * ex + y * ey for x, y in a]
            pb = [x * ex + y * ey for x, y in b]
            if min(pa) >= max(pb) - 1e-7 or min(pb) >= max(pa) - 1e-7:
                return False
    return True


# ---------------------------------------------------------------- aberturas (Fig. 19.7)


@dataclass(frozen=True)
class Furo:
    """Abertura retangular na laje: centro (xc, yc) no sistema do pilar, largura em x e altura
    em y (cm)."""
    xc: float
    yc: float
    largura: float
    altura: float

    @property
    def cantos(self) -> list[tuple[float, float]]:
        lx, ly = self.largura / 2.0, self.altura / 2.0
        return [(self.xc + sx * lx, self.yc + sy * ly) for sx in (-1, 1) for sy in (-1, 1)]

    def distancia_ao_pilar(self, b: float, h: float, diametro: float | None = None,
                           retangulos: list | None = None) -> float:
        """Menor distância entre a abertura e o contorno C. `retangulos`: a seção do pilar em L
        como união de retângulos (xc, yc, largura, altura), medida à seção real (D36)."""
        if retangulos:
            return min(math.hypot(max(0.0, abs(self.xc - xc) - (self.largura + w) / 2.0),
                                  max(0.0, abs(self.yc - yc) - (self.altura + a) / 2.0))
                       for xc, yc, w, a in retangulos)
        if diametro:
            dx = max(0.0, abs(self.xc) - self.largura / 2.0)
            dy = max(0.0, abs(self.yc) - self.altura / 2.0)
            return max(0.0, math.hypot(dx, dy) - diametro / 2.0)
        dx = max(0.0, abs(self.xc) - (self.largura + b) / 2.0)
        dy = max(0.0, abs(self.yc) - (self.altura + h) / 2.0)
        return math.hypot(dx, dy)

    def sobrepoe_pilar(self, b: float, h: float, diametro: float | None = None,
                       retangulos: list | None = None) -> bool:
        """A abertura invade a seção do pilar (encostar na face é permitido)?"""
        if retangulos:
            return any(abs(self.xc - xc) < (self.largura + w) / 2.0 - EPS
                       and abs(self.yc - yc) < (self.altura + a) / 2.0 - EPS
                       for xc, yc, w, a in retangulos)
        if diametro:
            dx = max(0.0, abs(self.xc) - self.largura / 2.0)
            dy = max(0.0, abs(self.yc) - self.altura / 2.0)
            return math.hypot(dx, dy) < diametro / 2.0 - EPS
        return (abs(self.xc) < (self.largura + b) / 2.0 - EPS
                and abs(self.yc) < (self.altura + h) / 2.0 - EPS)

    @property
    def poligono(self) -> list[tuple[float, float]]:
        lx, ly = self.largura / 2.0, self.altura / 2.0
        return [(self.xc - lx, self.yc - ly), (self.xc + lx, self.yc - ly),
                (self.xc + lx, self.yc + ly), (self.xc - lx, self.yc + ly)]

    def setor(self) -> tuple[float, float]:
        """(ângulo central, meia abertura) do setor entre as retas que saem do centro do pilar
        tangentes à abertura."""
        meio = math.atan2(self.yc, self.xc)
        rel = [_ang_rel(math.atan2(y, x), meio) for x, y in self.cantos]
        lo, hi = min(rel), max(rel)
        return meio + (lo + hi) / 2.0, (hi - lo) / 2.0


def _ang_rel(a: float, ref: float) -> float:
    """a − ref reduzido a (−π, π]."""
    d = (a - ref) % DOIS_PI
    return d - DOIS_PI if d > math.pi else d


def _cruzamentos_raio(p: Peca, ang: float) -> list[float]:
    """Parâmetros t ∈ (0, 1) em que a peça cruza a semirreta que sai da origem com ângulo ang."""
    dx, dy = math.cos(ang), math.sin(ang)
    ts = []
    if isinstance(p, Segmento):
        vx, vy = p.x1 - p.x0, p.y1 - p.y0
        den = vx * dy - vy * dx
        if abs(den) > EPS:
            ts.append(-(p.x0 * dy - p.y0 * dx) / den)
    else:
        if p.r < EPS or p.t1 - p.t0 < EPS:
            return []
        # (C + r·(cos a, sin a)) × (dx, dy) = 0  →  sen(ang − a) = −(C × dir)/r
        v = -(p.cx * dy - p.cy * dx) / p.r
        if abs(v) <= 1.0 + EPS:
            s = math.asin(max(-1.0, min(1.0, v)))
            for a in (ang - s, ang - math.pi + s):
                k = math.ceil((p.t0 - a) / DOIS_PI)
                a += k * DOIS_PI
                while a <= p.t1 + EPS:
                    ts.append((a - p.t0) / (p.t1 - p.t0))
                    a += DOIS_PI
    saida = []
    for t in ts:
        if EPS < t < 1.0 - EPS:
            x, y = p.ponto(t)
            if x * dx + y * dy > 0.0:          # na semirreta, e não no prolongamento oposto
                saida.append(t)
    return saida


def remover_setor(contorno: Contorno, centro: float, meia: float) -> Contorno:
    """Retira do contorno o trecho dentro do setor angular |ângulo − centro| < meia, visto do
    centro do pilar. Os pontos de corte são as interseções exatas de cada peça com as duas retas
    tangentes à abertura (Fig. 19.7), de modo que nenhum setor, por estreito que seja, escapa."""

    def fora(p: Peca, t: float) -> bool:
        x, y = p.ponto(t)
        return abs(_ang_rel(math.atan2(y, x), centro)) >= meia

    novas: list[Peca] = []
    for p in contorno.pecas:
        cortes = sorted({0.0, 1.0, *_cruzamentos_raio(p, centro - meia),
                         *_cruzamentos_raio(p, centro + meia)})
        for t0, t1 in zip(cortes, cortes[1:]):
            if t1 - t0 > EPS and fora(p, (t0 + t1) / 2.0):
                novas.append(p.trecho(t0, t1))
    return Contorno(novas)


def so_extremidades(contorno: Contorno, b: float, h: float, a: float) -> Contorno:
    """Pilar alongado ou pilar-parede (D46, critério opcional): de cada trecho reto do contorno
    do pilar retangular b × h fica só o comprimento a (1,5d) a partir de cada canto do pilar;
    os arcos ficam inteiros. Extrapolação do b1,red da fib Model Code 2010, 7.3.5.2 (trechos
    retos de até 3d por face): as forças cortantes se concentram nas extremidades."""
    bx, hy = b / 2.0, h / 2.0
    novas: list[Peca] = []
    for p in contorno.pecas:
        if not isinstance(p, Segmento):
            novas.append(p)
            continue
        horizontal = abs(p.y1 - p.y0) < EPS
        meia = bx if horizontal else hy
        if a >= meia - EPS:                         # face de até 3d: o trecho fica inteiro
            novas.append(p)
            continue
        eixo = "x" if horizontal else "y"
        for lo, hi in ((-meia, -meia + a), (meia - a, meia)):
            parte = _recortar(p, eixo, lo, hi)
            if parte is not None and parte.comprimento > EPS:
                novas.append(parte)
    return Contorno(novas)


def sem_faces(contorno: Contorno, b: float, h: float, faces: frozenset[str]) -> Contorno:
    """D55 (viga numa direção só): retira do contorno do pilar retangular b × h os trechos retos
    em frente às faces dadas, as faces com viga que não viraram borda livre (os verticais além
    de x = ±b/2 para as faces direita e esquerda, os horizontais além de y = ±h/2 para a
    superior e a inferior), como os de abertura; os arcos dos cantos ficam."""
    bx, hy = b / 2.0, h / 2.0
    novas: list[Peca] = []
    for p in contorno.pecas:
        face = None
        if isinstance(p, Segmento):
            if abs(p.x1 - p.x0) < EPS and abs(p.x0) > bx - EPS:       # vertical, em frente a x
                face = pm.DIREITA if p.x0 > 0.0 else pm.ESQUERDA
            elif abs(p.y1 - p.y0) < EPS and abs(p.y0) > hy - EPS:     # horizontal, em frente a y
                face = pm.SUPERIOR if p.y0 > 0.0 else pm.INFERIOR
        if face not in faces:
            novas.append(p)
    return Contorno(novas)


def aplicar_furos(contorno: Contorno, furos: list[Furo], b: float, h: float, d: float,
                  diametro: float | None = None, retangulos: list | None = None) -> Contorno:
    """Desconta do contorno os trechos ineficazes das aberturas a menos de 8d do contorno C (no
    pilar em L, medidos à seção real; as retas saem do CG da seção, a origem, D36)."""
    for furo in furos:
        if furo.distancia_ao_pilar(b, h, diametro, retangulos) < 8.0 * d:
            contorno = remover_setor(contorno, *furo.setor())
    return contorno
