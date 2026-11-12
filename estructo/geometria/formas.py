"""Formas de desenho da aba Desenho (pedidos de 09/11/2026 22h38 e 22h42): retângulo, polígono regular, círculo,
arco por três pontos e elipse, como poligonais (lista de pontos) para a planta desenhar e para os snaps.

Geometria analítica elementar (circunferência pelos três pontos: mediatrizes; elipse paramétrica
p(t) = c + a·cos t·u + b·sen t·v, com u o eixo maior e v ⟂ u). Sem Qt.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

Ponto = tuple[float, float]

PASSO_GRAUS = 5.0          # discretização das curvas (72 lados no círculo): visual e snap de extremidade


@dataclass(frozen=True)
class Forma:
    """Uma forma desenhada: a poligonal (fechada ou não) e os pontos notáveis (centro, quadrantes) para os snaps."""
    tipo: str
    pontos: tuple[Ponto, ...]
    fechada: bool = False
    notaveis: tuple[Ponto, ...] = field(default_factory=tuple)
    circulo: tuple[Ponto, float, float, float] | None = None   # J.19: (centro, raio, ângulo inicial, varredura) em rad

    def segmentos(self) -> list[tuple[Ponto, Ponto]]:
        pts = list(self.pontos) + ([self.pontos[0]] if self.fechada and len(self.pontos) > 2 else [])
        return [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]


def _limpo(v: float) -> float:
    r = round(v, 12)
    return 0.0 if r == 0 else r


def _p(x: float, y: float) -> Ponto:
    return (_limpo(x), _limpo(y))


def retangulo(a: Ponto, b: Ponto) -> Forma | None:
    """Dois cantos opostos, lados nos eixos x e y. Sem área: None."""
    if abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9:
        return None
    cantos = (a, (b[0], a[1]), b, (a[0], b[1]))
    centro = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return Forma("Retângulo", tuple(_p(*c) for c in cantos), True, (_p(*centro),))


def poligono_regular(centro: Ponto, vertice: Ponto, lados: int) -> Forma | None:
    """Polígono regular inscrito: centro e um vértice; os demais vértices giram 2π/n em torno do centro."""
    r = math.dist(centro, vertice)
    if lados < 3 or r < 1e-9:
        return None
    a0 = math.atan2(vertice[1] - centro[1], vertice[0] - centro[0])
    pts = tuple(_p(centro[0] + r * math.cos(a0 + 2 * math.pi * k / lados),
                   centro[1] + r * math.sin(a0 + 2 * math.pi * k / lados)) for k in range(lados))
    return Forma("Polígono", pts, True, (_p(*centro),))


def _quadrantes(c: Ponto, r: float) -> tuple[Ponto, ...]:
    return tuple(_p(c[0] + r * math.cos(k * math.pi / 2), c[1] + r * math.sin(k * math.pi / 2)) for k in range(4))


def circulo(centro: Ponto, ponto: Ponto) -> Forma | None:
    """Centro e um ponto da circunferência (o raio pode vir digitado como distância)."""
    r = math.dist(centro, ponto)
    if r < 1e-9:
        return None
    n = round(360.0 / PASSO_GRAUS)
    pts = tuple(_p(centro[0] + r * math.cos(2 * math.pi * k / n), centro[1] + r * math.sin(2 * math.pi * k / n))
                for k in range(n))
    return Forma("Círculo", pts, True, (_p(*centro),) + _quadrantes(centro, r), (_p(*centro), r, 0.0, 2 * math.pi))


def centro_por_tres_pontos(p1: Ponto, p2: Ponto, p3: Ponto) -> Ponto | None:
    """Centro da circunferência pelos três pontos (interseção das mediatrizes); alinhados: None."""
    (x1, y1), (x2, y2), (x3, y3) = p1, p2, p3
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    escala = max(math.dist(p1, p2), math.dist(p2, p3), math.dist(p1, p3), 1e-12)
    if abs(d) < 1e-9 * escala * escala:
        return None
    s1, s2, s3 = x1 * x1 + y1 * y1, x2 * x2 + y2 * y2, x3 * x3 + y3 * y3
    ux = (s1 * (y2 - y3) + s2 * (y3 - y1) + s3 * (y1 - y2)) / d
    uy = (s1 * (x3 - x2) + s2 * (x1 - x3) + s3 * (x2 - x1)) / d
    return (ux, uy)


def arco(p1: Ponto, p2: Ponto, p3: Ponto) -> Forma | None:
    """Arco do início p1 ao fim p3 passando por p2. O sentido (anti-horário ou horário) é o que contém p2."""
    c = centro_por_tres_pontos(p1, p2, p3)
    if c is None:
        return None
    r = math.dist(c, p1)
    ang = [math.atan2(p[1] - c[1], p[0] - c[0]) for p in (p1, p2, p3)]
    varredura = (ang[2] - ang[0]) % (2 * math.pi)            # anti-horário de p1 a p3
    if (ang[1] - ang[0]) % (2 * math.pi) > varredura:         # p2 fora do arco anti-horário: o arco é horário
        varredura -= 2 * math.pi
    n = max(2, math.ceil(abs(math.degrees(varredura)) / PASSO_GRAUS))
    pts = [(c[0] + r * math.cos(ang[0] + varredura * k / n), c[1] + r * math.sin(ang[0] + varredura * k / n))
           for k in range(n + 1)]
    pts[0], pts[-1] = p1, p3                                  # extremidades exatas (snap)
    meio = (c[0] + r * math.cos(ang[0] + varredura / 2), c[1] + r * math.sin(ang[0] + varredura / 2))
    return Forma("Arco", tuple(_p(*q) for q in pts), False, (_p(*c), _p(*meio)), (_p(*c), r, ang[0], varredura))


def elipse(centro: Ponto, fim_eixo: Ponto, semi_eixo_2: float) -> Forma | None:
    """Centro, a ponta do primeiro eixo (semi-eixo a e direção u) e o outro semi-eixo b, perpendicular."""
    a = math.dist(centro, fim_eixo)
    if a < 1e-9 or semi_eixo_2 < 1e-9:
        return None
    ux, uy = (fim_eixo[0] - centro[0]) / a, (fim_eixo[1] - centro[1]) / a
    vx, vy = -uy, ux
    b = semi_eixo_2
    n = round(360.0 / PASSO_GRAUS)
    pts = []
    for k in range(n):
        t = 2 * math.pi * k / n
        pts.append(_p(centro[0] + a * math.cos(t) * ux + b * math.sin(t) * vx,
                      centro[1] + a * math.cos(t) * uy + b * math.sin(t) * vy))
    vertices = tuple(_p(centro[0] + s * a * ux, centro[1] + s * a * uy) for s in (1, -1)) + \
        tuple(_p(centro[0] + s * b * vx, centro[1] + s * b * vy) for s in (1, -1))
    return Forma("Elipse", tuple(pts), True, (_p(*centro),) + vertices)


def distancia_a_reta(p: Ponto, a: Ponto, b: Ponto) -> float:
    """Distância do ponto p à reta por a e b (o segundo semi-eixo da elipse pelo terceiro clique)."""
    lx, ly = b[0] - a[0], b[1] - a[1]
    n = math.hypot(lx, ly)
    if n < 1e-12:
        return math.dist(p, a)
    return abs(lx * (p[1] - a[1]) - ly * (p[0] - a[0])) / n


CLIQUES = {"retangulo": 2, "poligono": 2, "circulo": 2, "arco": 3, "elipse": 3}


def forma_dos_cliques(comando: str, cliques: list[Ponto], lados: int = 6) -> Forma | None:
    """A forma do comando com os cliques dados (a prévia usa os cliques mais o cursor)."""
    if comando == "retangulo" and len(cliques) >= 2:
        return retangulo(cliques[0], cliques[1])
    if comando == "poligono" and len(cliques) >= 2:
        return poligono_regular(cliques[0], cliques[1], lados)
    if comando == "circulo" and len(cliques) >= 2:
        return circulo(cliques[0], cliques[1])
    if comando == "arco" and len(cliques) >= 3:
        return arco(cliques[0], cliques[1], cliques[2])
    if comando == "elipse" and len(cliques) >= 3:
        return elipse(cliques[0], cliques[1], distancia_a_reta(cliques[2], cliques[0], cliques[1]))
    return None
