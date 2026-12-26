"""Consultas de área, centro de gravidade e inércia em planta (Ver › Consultar: «Área e CG» e «Inércia por pontos»).
Sem Qt. Unidades: m, m², m⁴; ângulos em graus.

Coordenadas da planta: x para a direita, y para cima. As inércias são em relação aos eixos que passam pelo CG,
paralelos a x e a y:
- Ix = ∫ (y − yg)² dA, Iy = ∫ (x − xg)² dA, Ixy = ∫ (x − xg)(y − yg) dA;
- polígono simples: fórmulas do teorema de Green (Gere & Goodno, Mecânica dos Materiais, 7ª ed., apêndice D,
  propriedades de áreas planas; as mesmas de `geometria.secoes._poligono`);
- região com furos: soma das propriedades do contorno menos as dos furos, cada parte levada ao CG comum pelo teorema
  dos eixos paralelos (Steiner: I = Ig + A·d²; Ixy = Ixyg + A·dx·dy);
- eixos principais: I1,2 = (Ix + Iy)/2 ± √(((Ix − Iy)/2)² + Ixy²), tg 2α = −2·Ixy / (Ix − Iy), α medido de x no sentido
  anti-horário até o eixo de I1 (Gere & Goodno, seção 12.8 e 12.9, com a convenção de Ixy acima).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

Ponto = tuple[float, float]
TOL_AREA = 1e-12


@dataclass(frozen=True)
class PropriedadesPlanas:
    area: float          # m²
    xg: float            # m
    yg: float            # m
    ix: float            # m⁴, em torno do eixo paralelo a x pelo CG
    iy: float            # m⁴, em torno do eixo paralelo a y pelo CG
    ixy: float           # m⁴, produto de inércia no CG

    @property
    def principais(self) -> tuple[float, float, float]:
        """(I1, I2, α): inércias principais (I1 ≥ I2) e o ângulo α (graus, de −90 a 90) de x ao eixo de I1."""
        media = (self.ix + self.iy) / 2.0
        raio = math.hypot((self.ix - self.iy) / 2.0, self.ixy)
        if raio <= 1e-15 * max(1.0, abs(media)):
            return media, media, 0.0
        alfa = 0.5 * math.degrees(math.atan2(-2.0 * self.ixy, self.ix - self.iy))
        return media + raio, media - raio, alfa


def _integrais(poligono: Sequence[Ponto]) -> tuple[float, float, float, float, float, float]:
    """(A, Sx·, Sy·, ∫x², ∫y², ∫xy) assinados do polígono em torno da origem (Green)."""
    a = sx = sy = ixx = iyy = ixy = 0.0
    n = len(poligono)
    for i in range(n):
        x0, y0 = poligono[i]
        x1, y1 = poligono[(i + 1) % n]
        c = x0 * y1 - x1 * y0
        a += c
        sx += (x0 + x1) * c
        sy += (y0 + y1) * c
        ixx += (x0 * x0 + x0 * x1 + x1 * x1) * c
        iyy += (y0 * y0 + y0 * y1 + y1 * y1) * c
        ixy += (x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) * c
    return a / 2.0, sx / 6.0, sy / 6.0, ixx / 12.0, iyy / 12.0, ixy / 24.0


def de_regiao(contornos: Iterable[Sequence[Ponto]], furos: Iterable[Sequence[Ponto]] = ()) -> PropriedadesPlanas:
    """Propriedades da união dos contornos (sem sobreposição entre eles) menos os furos. Cada polígono vale nos dois
    sentidos (o sinal da área assinada é corrigido). ValueError se a área líquida não for positiva."""
    a = sx = sy = ixx = iyy = ixy = 0.0
    for sinal, poligonos in ((1.0, contornos), (-1.0, furos)):
        for p in poligonos:
            pts = [(float(x), float(y)) for x, y in p]
            if len(pts) < 3:
                continue
            pa, psx, psy, pxx, pyy, pxy = _integrais(pts)
            s = sinal if pa >= 0 else -sinal
            a, sx, sy = a + s * pa, sx + s * psx, sy + s * psy
            ixx, iyy, ixy = ixx + s * pxx, iyy + s * pyy, ixy + s * pxy
    if a <= TOL_AREA:
        raise ValueError("região sem área")
    xg, yg = sx / a, sy / a
    # Steiner: as integrais em torno da origem levadas ao CG
    return PropriedadesPlanas(a, xg, yg, iyy - a * yg * yg, ixx - a * xg * xg, ixy - a * xg * yg)


def de_poligono(pontos: Sequence[Ponto]) -> PropriedadesPlanas:
    """«Inércia por pontos»: o polígono fechado pelos pontos clicados."""
    if len(pontos) < 3:
        raise ValueError("são precisos três pontos ou mais")
    return de_regiao([pontos])


def combinar(partes: Iterable[PropriedadesPlanas]) -> PropriedadesPlanas:
    """Várias regiões somadas (área total e CG comum), com as inércias levadas ao CG comum (Steiner)."""
    partes = list(partes)
    a = sum(p.area for p in partes)
    if a <= TOL_AREA:
        raise ValueError("região sem área")
    xg = sum(p.area * p.xg for p in partes) / a
    yg = sum(p.area * p.yg for p in partes) / a
    ix = sum(p.ix + p.area * (p.yg - yg) ** 2 for p in partes)
    iy = sum(p.iy + p.area * (p.xg - xg) ** 2 for p in partes)
    ixy = sum(p.ixy + p.area * (p.xg - xg) * (p.yg - yg) for p in partes)
    return PropriedadesPlanas(a, xg, yg, ix, iy, ixy)
