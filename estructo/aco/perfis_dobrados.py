"""MET.7: linha média dos perfis formados a frio, com os raios de dobra. Só geometria, em mm. Sem Qt.

A seção é uma chapa de espessura constante que se dobra: basta a poligonal dos eixos das faces (`vertices`), e cada vértice vira
um arco de raio interno `raio` mais meia espessura. As medidas de entrada são as externas do catálogo. x horizontal, y vertical, alma
vertical em x = 0.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.modelo.perfis_metalicos import Perfil

U, UE, Z, ZE, CARTOLA, L = "U", "Ue", "Z", "Ze", "Cartola", "L"
FORMAS = (U, UE, Z, ZE, CARTOLA, L)
CAIXA_U, CAIXA_UE = "2U", "2Ue"                                          # dois perfis soldados pelas pontas das mesas
METADE = {CAIXA_U: U, CAIXA_UE: UE}


@dataclass(frozen=True)
class LinhaMedia:
    """`nos` (x, y) e `paredes` (i, j, t) da malha; `vertices` é a poligonal de cantos vivos da mesma seção."""
    nos: tuple[tuple[float, float], ...]
    paredes: tuple[tuple[int, int, float], ...]
    vertices: tuple[tuple[float, float], ...]
    t: float

    def girada(self, angulo: float) -> LinhaMedia:
        """A mesma linha nos eixos que fazem `angulo` (rad, anti-horário) com x."""
        c, s = math.cos(angulo), math.sin(angulo)
        nos, vertices = (tuple((x * c + y * s, y * c - x * s) for x, y in p) for p in (self.nos, self.vertices))
        return LinhaMedia(nos, self.paredes, vertices, self.t)

    def cantos_vivos(self, por_face: int = 10) -> LinhaMedia:
        """A mesma seção sem os raios de dobra."""
        return linha_media(self.vertices, self.t, 0.0, por_face)


def _divisoes(comprimento: float, maior: float, por_face: int) -> int:
    return max(2, math.ceil(por_face * comprimento / maior - 1e-9))


def linha_media(vertices, t: float, raio: float = 0.0, por_face: int = 10, por_dobra: int = 4) -> LinhaMedia:
    """Malha da poligonal `vertices`: a face mais larga leva `por_face` paredes, as outras na proporção (no mínimo duas), e cada
    dobra de raio interno `raio` > 0 leva `por_dobra`."""
    v = [(float(x), float(y)) for x, y in vertices]
    if t <= 0 or raio < 0 or len(v) < 2:
        raise ValueError("a seção dobrada precisa de espessura positiva, raio não negativo e ao menos dois vértices")
    lados = [math.dist(a, b) for a, b in zip(v, v[1:])]
    if min(lados) <= 0:
        raise ValueError("face de comprimento nulo na seção dobrada")
    rm = raio + t / 2 if raio > 0 else 0.0
    dirs = [((b[0] - a[0]) / c, (b[1] - a[1]) / c) for a, b, c in zip(v, v[1:], lados)]
    giros = [math.atan2(p[0] * q[1] - p[1] * q[0], p[0] * q[0] + p[1] * q[1]) for p, q in zip(dirs, dirs[1:])]
    recuos = [0.0, *(rm * math.tan(abs(g) / 2) for g in giros), 0.0]
    retos = [c - recuos[k] - recuos[k + 1] for k, c in enumerate(lados)]
    if min(retos) <= 0:
        raise ValueError("a dobra não cabe na face: raio grande demais para a largura")
    maior = max(retos)
    nos = [v[0]]
    for k, (d, reto) in enumerate(zip(dirs, retos)):
        x, y = v[k][0] + d[0] * recuos[k], v[k][1] + d[1] * recuos[k]
        n = _divisoes(reto, maior, por_face)
        nos += [(x + d[0] * reto * i / n, y + d[1] * reto * i / n) for i in range(1, n + 1)]
        if k < len(giros) and rm > 0:
            g = giros[k]
            s = math.copysign(1.0, g)
            fx, fy = nos[-1]
            cx, cy = fx - s * rm * d[1], fy + s * rm * d[0]              # centro da dobra, do lado para onde ela vira
            for i in range(1, por_dobra + 1):
                a = g * i / por_dobra
                rx, ry = fx - cx, fy - cy
                nos.append((cx + rx * math.cos(a) - ry * math.sin(a), cy + rx * math.sin(a) + ry * math.cos(a)))
    return LinhaMedia(tuple(nos), tuple((i, i + 1, t) for i in range(len(nos) - 1)), tuple(v), t)


def vertices(forma: str, h: float, b: float, t: float, d: float = 0.0, angulo: float = 90.0) -> list[tuple[float, float]]:
    """Poligonal dos eixos das faces pelas medidas externas: altura `h`, mesa `b`, enrijecedor (na cartola, aba) `d`. `angulo` é o
    do enrijecedor com a mesa, em graus. Na cartola `b` é a mesa de cima e `d` vai da face interna da alma à ponta (D-3061)."""
    if forma not in FORMAS:
        raise ValueError(f"forma de perfil dobrado desconhecida: {forma} (use {', '.join(FORMAS)})")
    com_d = forma in (UE, ZE, CARTOLA)
    if min(h, b, t) <= 0 or (com_d and d <= 0) or not 0 < angulo <= 90:
        raise ValueError("medidas do perfil dobrado têm de ser positivas e o ângulo do enrijecedor, de até 90°")
    a = math.radians(angulo)
    if forma == L:
        return [(0.0, h - t / 2), (0.0, 0.0), (b - t / 2, 0.0)]
    y = h - t
    if forma == CARTOLA:
        x, aba = b - t, d - t / 2
        return [(-aba, 0.0), (0.0, 0.0), (0.0, y), (x, y), (x, 0.0), (x + aba, 0.0)]
    if forma in (U, Z):
        x = b - t / 2
        return [(x, 0.0), (0.0, 0.0), (0.0, y), (x if forma == U else -x, y)]
    canto = t / 2 * math.tan(a / 2)                                      # da quina externa ao eixo, medida ao longo da face
    x, dd = b - t / 2 - canto, d - canto
    px, py = x + dd * math.cos(a), dd * math.sin(a)
    s = 1.0 if forma == UE else -1.0
    return [(px, py), (x, 0.0), (0.0, 0.0), (0.0, y), (s * x, y), (s * px, y - py)]


def perfil_dobrado(forma: str, h: float, b: float, t: float, d: float = 0.0, raio: float | None = None, angulo: float = 90.0,
                   por_face: int = 10, por_dobra: int = 4) -> LinhaMedia:
    """Linha média do perfil. Sem `raio`, a dobra tem raio interno igual à espessura (D-3060)."""
    return linha_media(vertices(forma, h, b, t, d, angulo), t, t if raio is None else raio, por_face, por_dobra)


def do_catalogo(p: Perfil, raio: float | None = None, por_face: int = 10, por_dobra: int = 4) -> LinhaMedia:
    """Linha média de um U ou Ue dobrado do catálogo."""
    if p.forma not in (U, UE) or p.tw != p.tf:
        raise ValueError(f"{p.nome} não é perfil dobrado")
    return perfil_dobrado(p.forma, p.h, p.b, p.tw, p.enrijecedor, raio, por_face=por_face, por_dobra=por_dobra)
