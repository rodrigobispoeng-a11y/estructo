"""O arco de circunferência do perfil curvo (AS.4c): a corda é a linha lançada e a flecha dá o raio. Sem Qt.

O ângulo `a` se mede no centro a partir do meio da corda, positivo para o lado do fim. Um vetor preso à seção gira com a tangente.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

Ponto3 = tuple[float, float, float]


def raio_da_flecha(corda: float, flecha: float) -> float:
    """R = (L²/4 + f²)/(2f), do triângulo retângulo de catetos L/2 e R − f."""
    return (corda * corda / 4.0 + flecha * flecha) / (2.0 * flecha)


def flecha_do_raio(corda: float, raio: float) -> float:
    """A do arco menor que a semicircunferência; ValueError quando o raio não alcança as duas pontas."""
    if raio < corda / 2.0 - 1e-9:
        raise ValueError("o raio é menor que a metade da distância entre as pontas")
    return raio - math.sqrt(max(0.0, raio * raio - corda * corda / 4.0))


def _escalar(a, b) -> float:
    return sum(p * q for p, q in zip(a, b))


@dataclass(frozen=True)
class Arco:
    centro: Ponto3
    x: Ponto3                    # da corda, do início para o fim
    n: Ponto3                    # do centro para o meio do arco
    raio: float
    a0: float
    a1: float

    @property
    def comprimento(self) -> float:
        return self.raio * (self.a1 - self.a0)

    @property
    def abertura(self) -> float:
        """rad: o ângulo central."""
        return self.a1 - self.a0

    @property
    def fora(self) -> Ponto3:
        """A normal do plano do arco."""
        (a, b, c), (d, e, f) = self.x, self.n
        return (b * f - c * e, c * d - a * f, a * e - b * d)

    def angulo(self, s: float) -> float:
        """Na abscissa `s` (m), medida ao longo do arco."""
        return self.a0 + s / self.raio

    def ponto(self, a: float) -> Ponto3:
        p, q = self.raio * math.sin(a), self.raio * math.cos(a)
        return tuple(c + p * u + q * v for c, u, v in zip(self.centro, self.x, self.n))

    def em(self, s: float) -> Ponto3:
        return self.ponto(self.angulo(s))

    def girar(self, v, a: float) -> Ponto3:
        """O vetor `v`, dado na seção do meio do arco, na seção do ângulo `a`."""
        p, q = _escalar(v, self.x), _escalar(v, self.n)
        s, c = math.sin(a), math.cos(a)
        return tuple(w + (p * c + q * s - p) * u + (q * c - p * s - q) * n for w, u, n in zip(v, self.x, self.n))

    def abscissa(self, p) -> float:
        """Do ponto do arco mais perto de `p`."""
        d = [u - v for u, v in zip(p, self.centro)]
        a = math.atan2(_escalar(d, self.x), _escalar(d, self.n))
        return min(self.comprimento, max(0.0, (a - self.a0) * self.raio))

    def no_prumo(self, p, d) -> float:
        """A abscissa do ponto do arco na vertical de `p`, com `d` a direção horizontal do plano dele; a ponta mais perto, se ela não o encontra."""
        dx, dn = _escalar(self.x, d), _escalar(self.n, d)
        quanto = _escalar([u - v for u, v in zip(p, self.centro)], d) / (self.raio * math.hypot(dx, dn))
        a = math.asin(min(1.0, max(-1.0, quanto))) - math.atan2(dn, dx)               # sen a · dx + cos a · dn = quanto
        return min(self.comprimento, max(0.0, (a - self.a0) * self.raio))

    def pontos(self, n: int) -> list[Ponto3]:
        """Os vértices da linha de `n` trechos iguais sobre o arco."""
        return [self.ponto(self.a0 + (self.a1 - self.a0) * k / n) for k in range(n + 1)]

    def deslocado(self, d, antes: float = 0.0, depois: float = 0.0) -> Arco:
        """O arco do perfil: `d`, o deslocamento na seção do meio, deixa os dois concêntricos; `antes` e `depois` (m na linha lançada) avançam as
        pontas."""
        no_raio = _escalar(d, self.n)
        fora = [v - no_raio * n for v, n in zip(d, self.n)]
        return replace(self, centro=tuple(c + v for c, v in zip(self.centro, fora)), raio=self.raio + no_raio, a0=self.a0 - antes / self.raio,
                       a1=self.a1 + depois / self.raio)


def pela_flecha(inicio, fim, lado, flecha: float) -> Arco:
    """O arco de `inicio` a `fim` com o meio a `flecha` da corda na direção `lado`, unitária e perpendicular a ela."""
    corda = math.dist(inicio, fim)
    r = raio_da_flecha(corda, flecha)
    a = math.atan2(corda / 2.0, r - flecha)
    return Arco(tuple((p + q) / 2.0 + (flecha - r) * n for p, q, n in zip(inicio, fim, lado)), tuple((q - p) / corda for p, q in zip(inicio, fim)),
                tuple(lado), r, -a, a)
