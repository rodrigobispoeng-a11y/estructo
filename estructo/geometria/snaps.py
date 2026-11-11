"""Snaps da planta de lançamento (J.1, ADR-0006). Sem Qt.

O cursor é levado a um ponto notável do desenho quando passa perto dele (raio em metros do modelo, que a planta
calcula a partir do raio em pixels e do zoom):
- Ponto: vértices e pontos de inserção (cantos de pilar, pontas de eixo de viga, vértices de laje);
- Interseção: cruzamento de dois segmentos (eixos e faces);
- Perpendicular: pé da perpendicular baixada do ponto base sobre um segmento;
- No eixo: ponto mais perto do cursor sobre o eixo de uma viga (pedido de 10/11/2026: a viga que chega inclinada
  também se apoia no eixo da outra, onde a perpendicular não cai);
- Ortogonal: o cursor anda só nas duas direções da cruz (eixos x e y, ou girados) a partir do ponto base;
- Distância digitada: comprimento, deslocamento relativo (@dx;dy), ponto absoluto (x;y) ou polar (r<ângulo em graus).

Ordem de prioridade quando mais de um se aplica: ponto, interseção, perpendicular, no eixo, ortogonal (a do AutoCAD com o
modo ortogonal ligado). Fórmulas de geometria analítica: interseção paramétrica de segmentos e projeção ortogonal
(O'Rourke, Computational Geometry in C, 2ª ed., seções 1.5 e 7.2).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Iterable, Sequence

import numpy as np

Ponto = tuple[float, float]
Segmento = tuple[Ponto, Ponto]

TIPOS_SNAP = ("Ponto", "Interseção", "Perpendicular", "No eixo", "Ortogonal")
# J.15g3 (pedido de 11/11/2026 01h58): ponto mais perto do cursor sobre qualquer segmento das referências; a planta o
# liga só na posição final da cota (o clique define o alinhamento da linha de cota)
SOBRE_A_LINHA = "Sobre a linha"
EPS = 1e-12


@dataclass(frozen=True)
class Snap:
    tipo: str
    ponto: Ponto


@dataclass(frozen=True)
class Referencias:
    """O que a planta oferece aos snaps: pontos notáveis e segmentos."""
    pontos: tuple[Ponto, ...] = ()
    segmentos: tuple[Segmento, ...] = ()
    eixos: tuple[Segmento, ...] = ()        # trechos dos eixos das vigas (snap No eixo)
    _matriz: np.ndarray = field(default=None, repr=False, compare=False)

    def matriz(self) -> np.ndarray:
        if self._matriz is None:
            object.__setattr__(self, "_matriz", np.asarray(self.pontos, dtype=float).reshape(-1, 2))
        return self._matriz


def _p(a) -> Ponto:
    return float(a[0]), float(a[1])


def intersecao(a, b, c, d) -> Ponto | None:
    """Cruzamento dos segmentos a–b e c–d (pontas incluídas); paralelos ou sem cruzamento → None."""
    a, b, c, d = _p(a), _p(b), _p(c), _p(d)
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    escala = math.hypot(*r) * math.hypot(*s)
    if escala <= EPS or abs(den) <= 1e-9 * escala:
        return None
    q = (c[0] - a[0], c[1] - a[1])
    t = (q[0] * s[1] - q[1] * s[0]) / den
    u = (q[0] * r[1] - q[1] * r[0]) / den
    tol = 1e-9
    if -tol <= t <= 1 + tol and -tol <= u <= 1 + tol:
        return a[0] + t * r[0], a[1] + t * r[1]
    return None


def pe_perpendicular(p, a, b) -> Ponto | None:
    """Pé da perpendicular de p sobre o segmento a–b; None se cair fora do trecho."""
    p, a, b = _p(p), _p(a), _p(b)
    dx, dy = b[0] - a[0], b[1] - a[1]
    n2 = dx * dx + dy * dy
    if n2 <= EPS:
        return None
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n2
    if not -1e-9 <= t <= 1 + 1e-9:
        return None
    return a[0] + t * dx, a[1] + t * dy


def _distancia_segmento(p: Ponto, a: Ponto, b: Ponto) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    n2 = dx * dx + dy * dy
    t = 0.0 if n2 <= EPS else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def ortogonal(base, cursor, angulo: float = 0.0) -> Ponto:
    """Projeta o cursor na direção da cruz (ângulo do eixo x local) mais próxima da direção base→cursor."""
    base, cursor = _p(base), _p(cursor)
    u = (math.cos(angulo), math.sin(angulo))
    v = (-u[1], u[0])
    d = (cursor[0] - base[0], cursor[1] - base[1])
    cu, cv = d[0] * u[0] + d[1] * u[1], d[0] * v[0] + d[1] * v[1]
    if abs(cu) >= abs(cv):
        return base[0] + cu * u[0], base[1] + cu * u[1]
    return base[0] + cv * v[0], base[1] + cv * v[1]


def na_distancia(base, alvo, distancia: float) -> Ponto:
    """Ponto a `distancia` de base na direção base→alvo."""
    base, alvo = _p(base), _p(alvo)
    dx, dy = alvo[0] - base[0], alvo[1] - base[1]
    n = math.hypot(dx, dy)
    if n <= 1e-9:
        raise ValueError("sem direção: o cursor está no ponto base")
    return base[0] + dx / n * distancia, base[1] + dy / n * distancia


_NUM = r"[-+]?\d+(?:[.,]\d+)?"


def _num(texto: str) -> float:
    return float(texto.replace(",", "."))


def ler_entrada(texto: str):
    """Valor digitado na planta. Vírgula ou ponto decimal; ponto e vírgula separa as coordenadas.
    "3,5" → ("distancia", 3.5); "@dx;dy" → ("relativo", (dx, dy)); "x;y" → ("coordenada", (x, y)), relativa ao
    ponto de referência quando há um (J.15f, pedido de 11/11/2026 01h48, como no TQS); "#x;y" → ("absoluto", (x, y));
    "r<graus" → ("polar", (r, rad)). Texto que não se lê → None."""
    t = (texto or "").strip().replace(" ", "")
    if m := re.fullmatch(rf"({_NUM})", t):
        d = _num(m[1])
        return ("distancia", d) if d > 0 else None
    if m := re.fullmatch(rf"@({_NUM});({_NUM})", t):
        return "relativo", (_num(m[1]), _num(m[2]))
    if m := re.fullmatch(rf"#({_NUM});({_NUM})", t):
        return "absoluto", (_num(m[1]), _num(m[2]))
    if m := re.fullmatch(rf"({_NUM});({_NUM})", t):
        return "coordenada", (_num(m[1]), _num(m[2]))
    if m := re.fullmatch(rf"@?({_NUM})<({_NUM})", t):
        r = _num(m[1])
        return ("polar", (r, math.radians(_num(m[2])))) if r > 0 else None
    return None


def ponto_digitado(entrada, base, cursor) -> Ponto:
    """Ponto da entrada lida (`ler_entrada`). Distância usa a direção base→cursor; relativo e polar, a base;
    coordenada (x;y), a base quando há uma, senão a origem (J.15f)."""
    tipo, valor = entrada
    if tipo == "absoluto" or (tipo == "coordenada" and base is None):
        return _p(valor)
    if tipo == "coordenada":
        tipo = "relativo"
    if base is None:
        raise ValueError("falta o ponto base")
    base = _p(base)
    if tipo == "relativo":
        return base[0] + valor[0], base[1] + valor[1]
    if tipo == "polar":
        r, a = valor
        return base[0] + r * math.cos(a), base[1] + r * math.sin(a)
    if cursor is None:
        raise ValueError("falta a direção")
    return na_distancia(base, cursor, valor)


def _mais_proximo(cursor: Ponto, pontos: Iterable[Ponto], raio: float) -> Ponto | None:
    melhor, dmin = None, raio
    for q in pontos:
        d = math.hypot(q[0] - cursor[0], q[1] - cursor[1])
        if d <= dmin:
            melhor, dmin = q, d
    return melhor


def resolver(cursor, refs: Referencias, raio: float, base=None, ativos: Iterable[str] | None = None,
             angulo_orto: float = 0.0) -> Snap | None:
    """Snap do cursor (None = ponto livre). `ativos` = tipos ligados (todos, se None)."""
    cursor = _p(cursor)
    ativos = set(TIPOS_SNAP if ativos is None else ativos)
    if "Ponto" in ativos and refs.pontos:
        m = refs.matriz()
        d = np.hypot(m[:, 0] - cursor[0], m[:, 1] - cursor[1])
        k = int(np.argmin(d))
        if d[k] <= raio:
            return Snap("Ponto", _p(m[k]))
    perto: list[Segmento] = []
    if {"Interseção", "Perpendicular"} & ativos:
        perto = [(_p(a), _p(b)) for a, b in refs.segmentos if _distancia_segmento(cursor, _p(a), _p(b)) <= raio]
    if "Interseção" in ativos and len(perto) > 1:
        cruzamentos = (intersecao(*perto[i], *perto[j]) for i in range(len(perto)) for j in range(i + 1, len(perto)))
        q = _mais_proximo(cursor, (c for c in cruzamentos if c is not None), raio)
        if q is not None:
            return Snap("Interseção", q)
    if base is not None and "Perpendicular" in ativos and perto:
        pes = (pe_perpendicular(base, a, b) for a, b in perto)
        q = _mais_proximo(cursor, (p for p in pes if p is not None), raio)
        if q is not None:
            return Snap("Perpendicular", q)
    if "No eixo" in ativos and refs.eixos:
        if base is not None and "Ortogonal" in ativos:
            # com o Ortogonal ligado, o ponto no eixo é onde o raio ortogonal o cruza (a direção não entorta)
            o = ortogonal(base, cursor, angulo_orto)
            alvos = (_raio_no_segmento(_p(base), o, _p(a), _p(b)) for a, b in refs.eixos)
            q = _mais_proximo(o, (t for t in alvos if t is not None), raio)
        else:
            q = _mais_proximo(cursor, (projecao_no_segmento(cursor, _p(a), _p(b)) for a, b in refs.eixos), raio)
        if q is not None:
            return Snap("No eixo", q)
    if SOBRE_A_LINHA in ativos and refs.segmentos:
        q = _mais_proximo(cursor, (projecao_no_segmento(cursor, _p(a), _p(b)) for a, b in refs.segmentos), raio)
        if q is not None:
            return Snap(SOBRE_A_LINHA, q)
    if base is not None and "Ortogonal" in ativos:
        return Snap("Ortogonal", ortogonal(base, cursor, angulo_orto))
    return None


def _raio_no_segmento(base: Ponto, por: Ponto, a: Ponto, b: Ponto) -> Ponto | None:
    """Cruzamento da reta base→por com o segmento a–b (pontas incluídas); None se paralelos ou fora do trecho."""
    d = (por[0] - base[0], por[1] - base[1])
    e = (b[0] - a[0], b[1] - a[1])
    det = d[0] * e[1] - d[1] * e[0]
    if abs(det) < EPS:
        return None
    rx, ry = a[0] - base[0], a[1] - base[1]
    s = (rx * d[1] - ry * d[0]) / det
    if not -EPS <= s <= 1 + EPS:
        return None
    return (a[0] + s * e[0], a[1] + s * e[1])


def projecao_no_segmento(p: Ponto, a: Ponto, b: Ponto) -> Ponto:
    """Ponto do segmento a–b mais perto de p (projeção ortogonal limitada ao trecho)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    comp2 = dx * dx + dy * dy
    if comp2 <= EPS:
        return a
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / comp2))
    return (a[0] + t * dx, a[1] + t * dy)


def referencias(pontos: Sequence[Ponto] = (), segmentos: Sequence[Segmento] = (),
                eixos: Sequence[Segmento] = ()) -> Referencias:
    """Referências sem pontos repetidos (vértices comuns a dois elementos)."""
    vistos: dict[tuple[float, float], Ponto] = {}
    for p in pontos:
        vistos.setdefault((round(p[0], 9), round(p[1], 9)), _p(p))
    return Referencias(tuple(vistos.values()), tuple((_p(a), _p(b)) for a, b in segmentos),
                       tuple((_p(a), _p(b)) for a, b in eixos))
