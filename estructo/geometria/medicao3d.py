"""Medição na vista 3D (pedidos do Eng. Rodrigo de 10/11/2026, 01h42–01h44). Só numpy: sem Qt e sem VTK.

Modos:
- Distância: do primeiro ponto (vértice ou ponto de uma face) até o segundo. Se o segundo clique cai numa face e não
  num vértice, vale o pé da perpendicular baixada do primeiro ponto sobre o plano dessa face (a distância
  perpendicular sai "fácil", sem caçar o ponto); num vértice, a distância inclinada de ponto a ponto.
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


@dataclass
class Medicao:
    modo: str
    pontos: tuple[Ponto3, ...]
    perpendicular: bool = False      # distância: o segundo ponto é o pé da perpendicular numa face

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
        """Rótulo na vista, em cm e graus, com vírgula decimal (como o resto do modelador)."""
        v = self.valor()

        def cm(m: float) -> str:
            return f"{m * 100:.1f}".replace(".", ",")
        if self.modo == "Distância":
            return f"{cm(v['distancia'])} cm" + (" ⟂" if self.perpendicular else "")
        if self.modo == "Ponto único":
            return f"X {cm(v['x'])} cm | Y {cm(v['y'])} cm | Z {cm(v['z'])} cm"
        if self.modo == "Ângulo":
            return f"{v['angulo']:.2f}°".replace(".", ",")
        if v["porcentagem"] is None:
            return "vertical"
        return f"{v['porcentagem']:.1f} % ({v['graus']:.1f}°)".replace(".", ",")

    def posicao_do_texto(self) -> Ponto3:
        p = [_v(x) for x in self.pontos]
        c = p[0] if self.modo in ("Ponto único", "Ângulo") else (p[0] + p[1]) / 2
        return tuple(float(x) for x in c)
