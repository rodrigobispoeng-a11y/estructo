"""Pilar «Poligonal» (importado do TQS, que só tem R, C e polígono) reconhecido como retângulo, L, U ou T (D-2061).

Sem Qt. O contorno do lance (`LancePilar.poligono`, coordenadas em planta relativas ao ponto do pilar, sem a rotação
do pilar: `geometria.solidos.contorno_do_pilar`) é girado para deixar as arestas nos eixos e comparado, vértice a
vértice (tolerância de 1 mm), com o contorno da calculadora (`secao_avulsa.contorno_poligonal`) nas quatro rotações
de 90°. Reconhecido, o lance vai pelo mesmo caminho do pilar «Em L/U/T» lançado no modelo (`pilares.dimensionamento`):
seção, 2ª ordem pelo método geral, cortante e torção por partes (`transversal_poligonal`) e a dispensa da 15.9.2 das
lâminas. A seção é a mesma: só muda o nome da forma, o que dá cortante, torção e lâminas que a seção poligonal
qualquer ainda não tem. Polígono que não é nenhuma dessas formas continua recusado (FormaNaoDimensionada).
Unidades: m e graus.
"""
from __future__ import annotations

import copy
import itertools
import math
from dataclasses import dataclass

TOL = 1e-3          # m: 1 mm entre vértices do polígono e do contorno da forma


@dataclass(frozen=True)
class FormaReconhecida:
    """Forma da calculadora (`DadosPilar`) e o ângulo absoluto (graus, anti-horário a partir do eixo x global) dos
    eixos da seção dela. `abas` no formato do `modelo.elementos.LancePilar` da forma do modelo (canto 1)."""
    forma: str                       # "retangular", "L", "U" ou "T"
    b: float
    h: float
    esp_x: float = 0.0
    esp_y: float = 0.0
    esp_x2: float = 0.0
    h2: float = 0.0
    angulo: float = 0.0              # graus

    @property
    def forma_modelo(self) -> str:
        return {"retangular": "Retangular", "L": "Em L", "U": "Em U", "T": "Em T"}[self.forma]

    @property
    def abas(self) -> list | None:
        """Abas do modelo que dão esta forma em `pilares.dimensionamento.geometria_do_lance` (giro 0)."""
        if self.forma == "retangular":
            return None
        if self.forma == "U":
            return [(self.b, self.esp_y), (self.h, self.esp_x), (self.h2 or self.h, self.esp_x2 or self.esp_x)]
        return [(self.b, self.esp_y), (self.h, self.esp_x)]


def _girar(pontos, graus: float):
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    return [(c * x - s * y, s * x + c * y) for x, y in pontos]


def _centrar(pontos):
    from estructo.geometria import poligonos as pg
    cx, cy = pg.centroide(list(pontos))
    return [(x - cx, y - cy) for x, y in pontos]


def _mesmos_vertices(a, b) -> bool:
    if len(a) != len(b):
        return False
    resto = list(b)
    for p in a:
        k = next((i for i, q in enumerate(resto) if abs(p[0] - q[0]) <= TOL and abs(p[1] - q[1]) <= TOL), None)
        if k is None:
            return False
        resto.pop(k)
    return True


def _sem_colineares(pontos):
    """Tira vértices no meio de uma aresta reta (o LDF do TQS pode repeti-los)."""
    pts = [p for i, p in enumerate(pontos) if math.dist(p, pontos[i - 1]) > TOL]
    out = []
    for i, p in enumerate(pts):
        a, c = pts[i - 1], pts[(i + 1) % len(pts)]
        if abs((p[0] - a[0]) * (c[1] - a[1]) - (p[1] - a[1]) * (c[0] - a[0])) > TOL * max(math.dist(a, c), TOL):
            out.append(p)
    return out


def _candidatos(n: int, xs, ys):
    """Parâmetros (forma, b, h, esp_x, esp_y, esp_x2, h2) a testar para um polígono ortogonal de n vértices com as
    coordenadas distintas xs, ys (origem no canto inferior esquerdo da caixa)."""
    b, h = xs[-1], ys[-1]
    if n == 4:
        yield ("retangular", b, h, 0.0, 0.0, 0.0, 0.0)
    elif n == 6:
        for tx, ty in itertools.product(xs[1:-1], ys[1:-1]):
            yield ("L", b, h, tx, ty, 0.0, 0.0)
    elif n == 8:
        for tx, xr, ty in itertools.product(xs[1:-1], xs[1:-1], ys[1:-1]):
            if xr > tx:
                for hl, hr in itertools.product(ys[1:], ys[1:]):
                    if max(hl, hr) == h:
                        yield ("U", b, hl, tx, ty, b - xr, hr)
        if len(xs) == 4:
            yield ("T", b, h, xs[2] - xs[1], h - ys[-2] if len(ys) >= 3 else 0.0, 0.0, 0.0)


def _contorno(forma, b, h, tx, ty, tx2, h2):
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
    if forma == "retangular":
        return _centrar([(0.0, 0.0), (b, 0.0), (b, h), (0.0, h)])
    cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma=forma, b=b, h=h, esp_x=tx, esp_y=ty, esp_x2=tx2, h2=h2))
    return None if furos else cont[0]


def reconhecer(poligono) -> FormaReconhecida | None:
    """Forma (retângulo, L, U ou T) do polígono em planta, ou None. O ângulo vem da aresta mais longa, mais k·90°."""
    pts = _sem_colineares([(float(x), float(y)) for x, y in poligono])
    if len(pts) not in (4, 6, 8):
        return None
    pts = _centrar(pts)
    i = max(range(len(pts)), key=lambda k: math.dist(pts[k], pts[k - 1]))
    (x0, y0), (x1, y1) = pts[i - 1], pts[i]
    base = math.degrees(math.atan2(y1 - y0, x1 - x0)) % 90.0
    for k in range(4):
        ang = base + 90.0 * k
        loc = _girar(pts, -ang)                                     # nos eixos da seção candidata
        if any(abs(a[0] - c[0]) > TOL and abs(a[1] - c[1]) > TOL for a, c in zip(loc, loc[1:] + loc[:1])):
            return None                                             # aresta fora dos eixos: não é ortogonal
        mx, my = min(p[0] for p in loc), min(p[1] for p in loc)
        xs = sorted({round(p[0] - mx, 6) for p in loc})
        ys = sorted({round(p[1] - my, 6) for p in loc})
        for forma, b, h, tx, ty, tx2, h2 in _candidatos(len(pts), xs, ys):
            try:
                cont = _contorno(forma, b, h, tx, ty, tx2, h2)
            except ValueError:
                continue
            if cont is not None and _mesmos_vertices(cont, loc):
                return FormaReconhecida(forma, b, h, tx, ty, tx2 if forma == "U" else 0.0,
                                        h2 if forma == "U" else 0.0, ang % 360.0)
    return None


def equivalente(pilar, lance):
    """(pilar, lance) com a forma do modelo no lugar do polígono, só para a geometria do dimensionamento (seção,
    lâminas, eixos): cópias rasas com forma, ângulo (radianos), canto 1, b, h e abas; o polígono sai. O pilar e o
    lance dados não mudam. Fora da forma «Poligonal», ou polígono não reconhecido, devolve os mesmos objetos."""
    if getattr(pilar, "forma", None) != "Poligonal" or not getattr(lance, "poligono", None):
        return pilar, lance
    r = reconhecer(lance.poligono)
    if r is None:
        return pilar, lance
    p, la = copy.copy(pilar), copy.copy(lance)
    p.forma, p.angulo, p.canto_abas = r.forma_modelo, math.radians(r.angulo), "Canto 1"
    la.poligono, la.b, la.h, la.abas = None, r.b, r.h, r.abas
    return p, la


def forma_do_pilar(pilar) -> str:
    """A forma do modelo que o pilar «Poligonal» toma quando todos os lances com polígono são a mesma forma
    reconhecida; senão a própria `pilar.forma`."""
    if getattr(pilar, "forma", None) != "Poligonal":
        return getattr(pilar, "forma", "Retangular")
    formas = set()
    for lance in getattr(pilar, "lances", None) or []:
        if not getattr(lance, "poligono", None):
            return pilar.forma
        r = reconhecer(lance.poligono)
        if r is None:
            return pilar.forma
        formas.add(r.forma_modelo)
    return formas.pop() if len(formas) == 1 else pilar.forma
