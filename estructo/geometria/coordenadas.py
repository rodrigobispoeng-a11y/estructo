"""J.19c (pedido de 11/11/2026 20h52, decisão das 20h58): coordenada interna e origem compartilhada.

O modelo guarda tudo na coordenada interna, a que se lança e se vê. A origem compartilhada diz onde fica o 0,0 interno
no sistema da arquitetura (ou da obra) e quanto o eixo X interno está girado nele: é o que a importação e a exportação
de IFC/DXF usam para cair na mesma origem das outras disciplinas. De fábrica é zero (o fluxo do TQS: a referência entra
na origem dela e o modelo é lançado por cima). O nível (Z) não entra: é o nível absoluto do edifício (Eng. Rodrigo,
20h53).

Mudança de referencial no plano (rotação de θ, anti-horária, seguida de translação; fórmula clássica de geometria
analítica, R(θ) = [[cos θ, −sen θ], [sen θ, cos θ]]):  c = O + R(θ)·i,  i = R(−θ)·(c − O). Sem Qt.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

Ponto = tuple[float, float]
TOLERANCIA = 1e-9


@dataclass(frozen=True)
class Referencial:
    x0: float = 0.0          # m: o 0,0 interno, no sistema compartilhado
    y0: float = 0.0
    rotacao: float = 0.0     # rad, anti-horário: o eixo X interno medido a partir do X compartilhado

    @property
    def identidade(self) -> bool:
        return abs(self.x0) < TOLERANCIA and abs(self.y0) < TOLERANCIA and abs(self.rotacao) < TOLERANCIA

    def compartilhada(self, p) -> Ponto:
        """Ponto interno → sistema compartilhado."""
        c, s = math.cos(self.rotacao), math.sin(self.rotacao)
        x, y = float(p[0]), float(p[1])
        return (self.x0 + c * x - s * y, self.y0 + s * x + c * y)

    def interna(self, q) -> Ponto:
        """Ponto do sistema compartilhado → interno."""
        c, s = math.cos(self.rotacao), math.sin(self.rotacao)
        dx, dy = float(q[0]) - self.x0, float(q[1]) - self.y0
        return (c * dx + s * dy, -s * dx + c * dy)


def _normalizar(angulo: float) -> float:
    """Ângulo em (−π; π]."""
    a = math.fmod(angulo, 2 * math.pi)
    if a <= -math.pi:
        a += 2 * math.pi
    elif a > math.pi:
        a -= 2 * math.pi
    return a


def por_ponto(interno, compartilhado, rotacao: float = 0.0) -> Referencial:
    """O ponto conhecido: um ponto da planta (interno) e as coordenadas dele no sistema compartilhado, com a rotação
    dada. O = c − R(θ)·i."""
    if not all(math.isfinite(float(v)) for v in (*interno, *compartilhado, rotacao)):
        raise ValueError("coordenadas inválidas")
    giro = Referencial(0.0, 0.0, _normalizar(rotacao)).compartilhada(interno)
    return Referencial(float(compartilhado[0]) - giro[0], float(compartilhado[1]) - giro[1], _normalizar(rotacao))


def por_dois_pontos(interno1, compartilhado1, interno2, compartilhado2) -> Referencial:
    """Dois pontos conhecidos: a rotação é a diferença das direções 1→2 nos dois sistemas; a distância entre eles não
    precisa ser a mesma (a escala não muda; vale a direção)."""
    di = (float(interno2[0]) - float(interno1[0]), float(interno2[1]) - float(interno1[1]))
    dc = (float(compartilhado2[0]) - float(compartilhado1[0]), float(compartilhado2[1]) - float(compartilhado1[1]))
    if math.hypot(*di) < 1e-6 or math.hypot(*dc) < 1e-6:
        raise ValueError("os dois pontos coincidem")
    teta = math.atan2(dc[1], dc[0]) - math.atan2(di[1], di[0])
    return por_ponto(interno1, compartilhado1, teta)


def do_projeto(projeto) -> Referencial:
    """O referencial guardado no projeto (origem_x, origem_y, rotacao_origem)."""
    return Referencial(float(getattr(projeto, "origem_x", 0.0) or 0.0), float(getattr(projeto, "origem_y", 0.0) or 0.0),
                       float(getattr(projeto, "rotacao_origem", 0.0) or 0.0))
