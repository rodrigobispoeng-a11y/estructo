"""Medição na vista 3D (pedidos do Eng. Rodrigo de 10/11/2026, 01h42–01h44). Só numpy: sem Qt e sem VTK.

Modos:
- Distância (captura do J.21, pedido de 11/11/2026 22h28, sempre priorizando a medida ortogonal; ver
  `segundo_ponto_distancia`):
  - primeiro ponto num vértice: o segundo num vértice dá a distância livre de vértice a vértice; numa face, o pé da
    perpendicular baixada do vértice sobre o plano dela;
  - primeiro ponto numa face: o segundo numa face dá a distância ao longo do eixo global (X, Y ou Z) mais próximo da
    normal dela, até o plano dela (a medida ortogonal entre as duas faces); face muito inclinada (mais de
    `ANGULO_EIXO_GRAUS` de todos os eixos): o pé da perpendicular;
  - com Shift (ou sem face e sem vértice), o ponto clicado, livre.
- Ponto único: as coordenadas do ponto (com magnetismo no vértice mais perto).
- Ângulo: vértice e um ponto em cada lado; o ângulo entre as duas retas.
- Inclinação: entre dois pontos, Δz sobre a distância horizontal, em % (negativa quando desce do primeiro para o
  segundo) e em graus.

Fórmulas de geometria analítica (O'Rourke, Computational Geometry in C, 2ª ed., seção 7.2): projeção ortogonal de p
no plano (a, n): p − ((p − a)·n / |n|²)·n; ângulo entre u e v: atan2(|u × v|, u·v).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

Ponto3 = tuple[float, float, float]
MODOS_MEDICAO = ("Distância", "Ponto único", "Ângulo", "Inclinação")
PONTOS_POR_MODO = {"Distância": 2, "Ponto único": 1, "Ângulo": 3, "Inclinação": 2}


def _v(p) -> np.ndarray:
    return np.asarray(p, dtype=np.float64)


def pe_no_plano(p, ponto_plano, normal) -> Ponto3:
    """Pé da perpendicular de p sobre o plano que passa por `ponto_plano` com a normal dada."""
    p, a, n = _v(p), _v(ponto_plano), _v(normal)
    q = p - (float((p - a) @ n) / float(n @ n)) * n
    return tuple(float(c) for c in q)


def angulo_graus(vertice, a, b) -> float:
    """Ângulo em graus entre as retas vértice–a e vértice–b (0 a 180)."""
    o = _v(vertice)
    u, w = _v(a) - o, _v(b) - o
    if np.linalg.norm(u) < 1e-12 or np.linalg.norm(w) < 1e-12:
        raise ValueError("lado sem comprimento")
    return math.degrees(math.atan2(float(np.linalg.norm(np.cross(u, w))), float(u @ w)))


def inclinacao(p, q) -> tuple[float, float] | None:
    """(porcentagem, graus) de p para q; None se os dois estão na mesma vertical (inclinação indefinida)."""
    p, q = _v(p), _v(q)
    horizontal = math.hypot(q[0] - p[0], q[1] - p[1])
    if horizontal < 1e-9:
        return None
    dz = float(q[2] - p[2])
    return 100.0 * dz / horizontal, math.degrees(math.atan2(dz, horizontal))


ANGULO_EIXO_GRAUS = 30.0     # hipótese (D-84): face até 30° de um eixo global ainda mede ao longo desse eixo
EIXOS = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}


def eixo_da_normal(normal) -> str | None:
    """Eixo global mais próximo da normal (X, Y ou Z), se a até ANGULO_EIXO_GRAUS dele; None se a face é inclinada."""
    n = _v(normal)
    norma = float(np.linalg.norm(n))
    if norma < 1e-12:
        return None
    nome = max(EIXOS, key=lambda e: abs(float(n @ _v(EIXOS[e]))))
    cosseno = abs(float(n @ _v(EIXOS[nome]))) / norma
    return nome if cosseno >= math.cos(math.radians(ANGULO_EIXO_GRAUS)) - 1e-12 else None


def ao_longo_do_eixo(p, eixo: str, ponto_plano, normal) -> Ponto3 | None:
    """Ponto em que a reta por p na direção do eixo global encontra o plano (a, n): q = p + t·e, com
    t = ((a − p)·n)/(e·n) (interseção reta–plano, geometria analítica elementar). None se a reta é paralela ao plano."""
    p, a, n, e = _v(p), _v(ponto_plano), _v(normal), _v(EIXOS[eixo])
    den = float(e @ n)
    if abs(den) < 1e-12:
        return None
    q = p + (float((a - p) @ n) / den) * e
    return tuple(float(c) for c in q)


def segundo_ponto_distancia(primeiro, tipo1: str, segundo, tipo2: str, normal2=None,
                            livre: bool = False) -> tuple[Ponto3, str]:
    """J.21: o segundo ponto da distância e como ele foi capturado ("livre", "vertice", "perpendicular" ou
    "ortogonal X/Y/Z"). tipo = "vertice", "face" ou "livre" (ponto sem face nem vértice)."""
    segundo = tuple(float(c) for c in segundo)
    if livre or tipo2 == "livre" or normal2 is None or float(np.linalg.norm(_v(normal2))) < 1e-12:
        return segundo, "livre"
    if tipo2 == "vertice":
        return segundo, "vertice"
    if tipo1 == "face":
        eixo = eixo_da_normal(normal2)
        if eixo is not None:
            q = ao_longo_do_eixo(primeiro, eixo, segundo, normal2)
            if q is not None:
                return q, f"ortogonal {eixo}"
    return pe_no_plano(primeiro, segundo, normal2), "perpendicular"


@dataclass
class Medicao:
    modo: str
    pontos: tuple[Ponto3, ...]
    perpendicular: bool = False      # distância: o segundo ponto é o pé da perpendicular numa face
    como: str = ""                   # J.21: "ortogonal X/Y/Z" quando a distância seguiu um eixo global

    def valor(self) -> dict:
        """Grandezas da medição (comprimentos em m; o texto converte para cm)."""
        p = [_v(x) for x in self.pontos]
        if self.modo == "Distância":
            d = p[1] - p[0]
            return {"distancia": float(np.linalg.norm(d)), "dx": float(d[0]), "dy": float(d[1]), "dz": float(d[2])}
        if self.modo == "Ponto único":
            return {"x": float(p[0][0]), "y": float(p[0][1]), "z": float(p[0][2])}
        if self.modo == "Ângulo":
            return {"angulo": angulo_graus(*self.pontos)}
        if self.modo == "Inclinação":
            r = inclinacao(*self.pontos)
            return {"porcentagem": None if r is None else r[0], "graus": None if r is None else r[1]}
        raise ValueError(f"modo de medição '{self.modo}' desconhecido")

    def texto(self) -> str:
        """Rótulo na vista, com vírgula decimal (como o resto do modelador): comprimentos na unidade de medição do
        projeto (m, cm ou mm; cm por padrão, pedido de 27/11/2026) e ângulos em graus."""
        from estructo import unidades as un
        v = self.valor()
        u = un.unidade_de_apresentacao("medicao")
        casas = un.casas_de_apresentacao("medicao", un.CASAS_MEDICAO.get(u, 1))

        def cm(m: float) -> str:
            return f"{un.de_interna(m, 'medicao', u):.{casas}f}".replace(".", ",")     # sem ponto de milhar
        if self.modo == "Distância":
            if self.como.startswith("ortogonal"):
                return f"{cm(v['distancia'])} {u} (eixo {self.como[-1]})"
            # J.21: sem o "⟂", que a fonte do VTK não tem (saía em branco na vista)
            return f"{cm(v['distancia'])} {u}" + (" (perp.)" if self.perpendicular else "")
        if self.modo == "Ponto único":
            return f"X {cm(v['x'])} {u} | Y {cm(v['y'])} {u} | Z {cm(v['z'])} {u}"
        if self.modo == "Ângulo":
            return f"{v['angulo']:.2f}°".replace(".", ",")
        if v["porcentagem"] is None:
            return "vertical"
        return f"{v['porcentagem']:.1f} % ({v['graus']:.1f}°)".replace(".", ",")

    def posicao_do_texto(self) -> Ponto3:
        p = [_v(x) for x in self.pontos]
        c = p[0] if self.modo in ("Ponto único", "Ângulo") else (p[0] + p[1]) / 2
        return tuple(float(x) for x in c)
