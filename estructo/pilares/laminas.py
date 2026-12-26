"""Lâminas do pilar (U.11d, D-232): a seção do pilar retangular, em L ou em U dividida em lâminas retangulares, para o
pórtico com `Pilar.pilar_parede = "Discretizado"` (frente da Análise) e para o dimensionamento por lâmina (depois do
caso CT-D6: o TQS discretiza a L, a U e o pilar-parede em lâminas, segundo o Eng. Rodrigo, 14/11/2026). Sem Qt; m.

Eixos locais (u, v) do pilar (os de `geometria.solidos.poligono_abas`, sem o ângulo do pilar), com a origem no
centroide da seção, como o `contrato.LancePilar.secao`. As lâminas não se sobrepõem:
- retangular b × h: uma lâmina pelo eixo maior;
- em L (abas [(lx, ex), (ly, ey)]): a aba ao longo de u inteira, lx × ex, e a aba ao longo de v sem o trecho comum,
  ey × (ly − ex); os outros cantos espelham a do canto 1;
- em U (abas [(lx, ea), (l1, e1), (l2, e2)]): a alma inteira, lx × ea, e as abas e1 × (l1 − ea) e e2 × (l2 − ea).
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class LaminaPilar:
    """Lâmina retangular: eixo médio de (u0, v0) a (u1, v1) e espessura, em m, nos eixos locais com a origem no
    centroide da seção. O eixo 1 da lâmina vai de (u0, v0) para (u1, v1); o eixo 2 é o 1 girado de +90°."""
    id: str
    u0: float
    v0: float
    u1: float
    v1: float
    espessura: float

    @property
    def comprimento(self) -> float:
        return math.hypot(self.u1 - self.u0, self.v1 - self.v0)

    @property
    def area(self) -> float:
        return self.comprimento * self.espessura

    @property
    def centro(self) -> tuple[float, float]:
        return (self.u0 + self.u1) / 2.0, (self.v0 + self.v1) / 2.0


def _retangulos(forma: str, b: float, h: float, abas, canto: str):
    """[(id, u_min, v_min, u_max, v_max, eixo)] no sistema do canto 1 da caixa; eixo "u" ou "v" é a direção da aba
    (a do eixo médio, mesmo quando a aba é mais curta que a espessura)."""
    if forma == "Retangular":
        return [("L1", 0.0, 0.0, b, h, "u" if b >= h else "v")]
    if forma == "Em L":
        (lx, ex), (ly, ey) = abas
        rs = [("L1", 0.0, 0.0, lx, ex, "u"), ("L2", 0.0, ex, ey, ly, "v")]
        ex_, ey_ = canto in ("Canto 2", "Canto 3"), canto in ("Canto 3", "Canto 4")
        out = []
        for i, u0, v0, u1, v1, e in rs:
            if ex_:
                u0, u1 = lx - u1, lx - u0
            if ey_:
                v0, v1 = ly - v1, ly - v0
            out.append((i, u0, v0, u1, v1, e))
        return out
    if forma == "Em U":
        (lx, ea), (l1, e1), (l2, e2) = abas
        return [("L1", 0.0, 0.0, lx, ea, "u"), ("L2", 0.0, ea, e1, l1, "v"), ("L3", lx - e2, ea, lx, l2, "v")]
    if forma == "Em T":
        (lx, em), (ly, ea) = abas                        # mesa em cima, alma centrada (`solidos.poligono_abas`)
        xa = (lx - ea) / 2.0
        return [("L1", 0.0, ly - em, lx, ly, "u"), ("L2", xa, 0.0, xa + ea, ly - em, "v")]
    raise ValueError(f"pilar {forma!r} sem lâminas (só retangular, em L, em U e em T)")


def laminas_da_secao(forma: str, b: float, h: float, abas=None, canto: str = "Canto 1") -> list[LaminaPilar]:
    """Lâminas da seção (`forma` como em `modelo.elementos.FORMAS_PILAR`), origem no centroide."""
    if forma in ("Em L", "Em U", "Em T") and not abas:
        from estructo.modelo.elementos import abas_padrao
        abas = abas_padrao(forma, b, h)
    rs = _retangulos(forma, b, h, abas, canto)
    if any(u1 - u0 <= 0.0 or v1 - v0 <= 0.0 for _, u0, v0, u1, v1, _ in rs):
        raise ValueError("lâmina sem dimensão: confira as abas")
    area = sum((u1 - u0) * (v1 - v0) for _, u0, v0, u1, v1, _ in rs)
    uc = sum((u1 - u0) * (v1 - v0) * (u0 + u1) / 2.0 for _, u0, v0, u1, v1, _ in rs) / area
    vc = sum((u1 - u0) * (v1 - v0) * (v0 + v1) / 2.0 for _, u0, v0, u1, v1, _ in rs) / area
    out = []
    for i, u0, v0, u1, v1, eixo in rs:
        lu, lv = u1 - u0, v1 - v0
        if eixo == "u":                                  # eixo ao longo de u
            vm = (v0 + v1) / 2.0 - vc
            out.append(LaminaPilar(i, u0 - uc, vm, u1 - uc, vm, lv))
        else:                                            # eixo ao longo de v
            um = (u0 + u1) / 2.0 - uc
            out.append(LaminaPilar(i, um, v0 - vc, um, v1 - vc, lu))
    return out


def laminas_do_pilar(pilar, lance) -> list[LaminaPilar]:
    """Lâminas do `modelo.elementos.Pilar` no lance do modelo (`modelo.elementos.LancePilar`), nos eixos locais com a
    origem no centroide; o ângulo do pilar e a posição do centroide em planta ficam com quem usa (o gerador do
    pórtico, D-232)."""
    return laminas_da_secao(pilar.forma, lance.b, lance.h, getattr(lance, "abas", None),
                            getattr(pilar, "canto_abas", "Canto 1"))
