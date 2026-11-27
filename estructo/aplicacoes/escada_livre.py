"""Textos das escadas sem sobrepor à geometria (pedido do Eng. Rodrigo, 23/11/2026: «verifique a posição das cotas,
para não sobrepor à geometria»; regra de desenho técnico, texto nunca sobre linha, NBR 10067/8403). Sem Qt.

A rotina de escadas põe cada texto numa posição fixa; quando essa posição cai sobre uma linha (o gancho de 7 cm
encostado na perna, a chamada sobre a chamada da faixa), o texto vai para a primeira posição livre de uma lista de
candidatas, começando pela da rotina. Ocupado = as linhas das primitivas, os ferros, as caixas dos textos e as cotas
já desenhadas, mais as caixas reservadas (as chamadas dos ferros, que só se escrevem na representação).
"""
from __future__ import annotations

import math

from estructo.aplicacoes import sapata_desenho as sd


class Ocupacao:
    """As linhas e caixas já ocupadas na folha `f` (sapata_desenho._Folha), lidas uma vez e acrescidas a cada texto
    posto."""

    def __init__(self, f, objetos=None):
        self.f = f
        self.segs: list = []
        for o in (f.objetos if objetos is None else objetos):
            self.acrescentar(o)

    def acrescentar(self, o) -> None:
        if o.primitiva is not None:
            p = o.primitiva
            pts = list(p.pontos)
            if p.tipo == "Círculo" and pts:
                (x, y), r = pts[0], p.raio
                pts, fechar = [(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)], True
            else:
                fechar = p.fechada
            self._linha(pts, fechar)
        elif o.ferro is not None:
            self._linha(list(o.ferro.pontos), o.ferro.fechada)
        elif o.anotacao is not None:
            a = o.anotacao
            if a.tipo == "Texto" and a.pontos:
                (x, y), h = a.pontos[0], a.altura_texto * self.f.mm
                w = len(a.texto) * sd.LARGURA_LETRA * h
                c, s = math.cos(a.angulo), math.sin(a.angulo)
                self._linha([(x + c * u - s * v, y + s * u + c * v) for u, v in ((0, 0), (w, 0), (w, h), (0, h))],
                            True)
            elif a.tipo in ("Cota alinhada", "Cota linear") and len(a.pontos) == 3:
                (x1, y1), (x2, y2), (px, py) = a.pontos
                L = math.hypot(x2 - x1, y2 - y1)
                if L > 1e-12:
                    n = (-(y2 - y1) / L, (x2 - x1) / L)
                    d = (px - x1) * n[0] + (py - y1) * n[1]
                    q1, q2 = (x1 + n[0] * d, y1 + n[1] * d), (x2 + n[0] * d, y2 + n[1] * d)
                    self._linha([(x1, y1), q1, q2, (x2, y2)], False)
                    # o texto da cota, do lado de cima da linha (cotas._cota_reta), reservado
                    mm = self.f.mm
                    ang = math.atan2(q2[1] - q1[1], q2[0] - q1[0])
                    ang = ang - math.pi if abs(ang) > math.pi / 2 + 1e-9 else ang
                    m = ((q1[0] + q2[0]) / 2, (q1[1] + q2[1]) / 2)
                    self.reservar(a.texto or "000", (m[0] - math.sin(ang) * mm, m[1] + math.cos(ang) * mm), ang,
                                  a.altura_texto or sd.TEXTO_MM)

    def _linha(self, pts, fechar) -> None:
        for a, b in zip(pts, pts[1:] + (pts[:1] if fechar else [])):
            self.segs.append((tuple(a), tuple(b)))

    def caixa(self, texto, base, ang, alt_mm=None):
        """(centro, ângulo, meia largura, meia altura) do texto com a linha de base no meio em `base`."""
        h = (alt_mm or sd.TEXTO_MM) * self.f.mm
        w = len(texto) * sd.LARGURA_LETRA * h
        return ((base[0] - math.sin(ang) * h / 2, base[1] + math.cos(ang) * h / 2), ang, w / 2, h / 2)

    def reservar(self, texto, base, ang, alt_mm=None) -> None:
        (cx, cy), a, hw, hh = self.caixa(texto, base, ang, alt_mm)
        c, s = math.cos(a), math.sin(a)
        self._linha([(cx + c * u - s * v, cy + s * u + c * v) for u, v in ((-hw, -hh), (hw, -hh), (hw, hh),
                                                                          (-hw, hh))], True)

    def livre(self, texto, base, ang, alt_mm=None, folga=None) -> bool:
        (cx, cy), a, hw, hh = self.caixa(texto, base, ang, alt_mm)
        g = 0.5 * self.f.mm if folga is None else folga            # 0,5 mm de papel entre o texto e a linha
        hw, hh = hw + g, hh + g
        c, s = math.cos(a), math.sin(a)
        raio = math.hypot(hw, hh)
        for (x1, y1), (x2, y2) in self.segs:
            if max(x1, x2) < cx - raio or min(x1, x2) > cx + raio or max(y1, y2) < cy - raio or min(y1, y2) > cy + raio:
                continue
            u1, v1 = c * (x1 - cx) + s * (y1 - cy), -s * (x1 - cx) + c * (y1 - cy)
            u2, v2 = c * (x2 - cx) + s * (y2 - cy), -s * (x2 - cx) + c * (y2 - cy)
            if _corta(u1, v1, u2, v2, hw, hh):
                return False
        return True

    def escolher(self, texto, candidatas, alt_mm=None):
        """A primeira (base, ângulo) livre; nenhuma livre: a primeira (a da rotina)."""
        for base, ang in candidatas:
            if self.livre(texto, base, ang, alt_mm):
                return base, ang
        return candidatas[0]


def _corta(u1, v1, u2, v2, hw, hh) -> bool:
    """O segmento corta o retângulo |u| ≤ hw, |v| ≤ hh (Liang–Barsky)."""
    t0, t1 = 0.0, 1.0
    du, dv = u2 - u1, v2 - v1
    for p, q in ((-du, u1 + hw), (du, hw - u1), (-dv, v1 + hh), (dv, hh - v1)):
        if abs(p) < 1e-15:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                return False
    return True
