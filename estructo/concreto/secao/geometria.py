"""Geometria da seção do núcleo: contornos (com furos) e barras pontuais. Sem Qt. Unidades: m e m².

Cada contorno é uma lista de vértices (x, y). Os contornos externos são guardados no sentido anti-horário e os
furos no horário, de modo que as integrais de Green somam com o sinal certo sem caso especial.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.concreto.secao.materiais import Aco, Concreto
from estructo.unidades import mm_para_m


def area_assinada(pontos) -> float:
    p = np.asarray(pontos, dtype=float)
    x, y = p[:, 0], p[:, 1]
    q = np.concatenate((p[1:], p[:1]))           # o vértice seguinte (`np.roll(p, -1, axis=0)`, mais barato: PG.70)
    return 0.5 * float(np.sum(x * q[:, 1] - q[:, 0] * y))


def _orientado(pontos, anti_horario: bool) -> np.ndarray:
    p = np.asarray(pontos, dtype=float)
    if len(p) < 3:
        raise ValueError("contorno com menos de três vértices")
    # fechado: a conta do `np.allclose` (rtol 1e-5, atol 1e-8), em escalares (PG.70)
    if all(abs(a - b) <= 1e-8 + 1e-5 * abs(b) for a, b in zip(p[0].tolist(), p[-1].tolist())):
        p = p[:-1]
    a = area_assinada(p)
    if abs(a) < 1e-14:
        raise ValueError("contorno de área nula")
    return p if (a > 0) == anti_horario else p[::-1].copy()


@dataclass(frozen=True)
class Barra:
    """Barra da seção: posição (x, y) em m no sistema da seção; bitola em mm (ADR-0001, armadura em mm)."""
    x: float
    y: float
    bitola_mm: float
    aco: Aco = field(default_factory=Aco)

    def __post_init__(self) -> None:
        if not 3.0 <= self.bitola_mm <= 50.0:    # NBR 7480: bitolas de 5 a 40 mm; fora de 3–50 é erro de unidade
            raise ValueError(f"bitola fora da faixa em mm: {self.bitola_mm}")

    @property
    def area(self) -> float:
        """Área em m²."""
        d = mm_para_m(self.bitola_mm)
        return math.pi * d ** 2 / 4.0


@dataclass
class SecaoConcreto:
    """Seção de concreto armado qualquer.

    `descontar_concreto_nas_barras`: a área das barras é tirada do concreto (σ líquida = σs − σc no ponto da barra).
    `divisoes_malha` (D-2626): n > 0 põe os limites de encurtamento do ELU (pivôs B e C) no centro do quadro extremo de
    uma malha de n × n quadros, como o TQS Pilar, em vez da borda; 0 = na borda (17.2.2). Só na seção retangular.
    """
    concreto: Concreto
    contornos: list[np.ndarray] = field(default_factory=list)   # externos, anti-horários
    furos: list[np.ndarray] = field(default_factory=list)       # horários
    barras: list[Barra] = field(default_factory=list)
    descontar_concreto_nas_barras: bool = True
    divisoes_malha: int = 0

    def __post_init__(self) -> None:
        self.contornos = [_orientado(c, True) for c in self.contornos]
        self.furos = [_orientado(f, False) for f in self.furos]

    def __getstate__(self) -> dict:
        """Estado para o pickle sem o cache da integração (`integracao._geometria`: dados fixos e a memória dos planos
        de ruína, até ~25 MB por seção). Ele vale só neste processo (a chave é pela identidade dos objetos, que muda
        ao desserializar) e ia junto em cada resultado de pilar devolvido pelos processos de trabalho: na OBRA-4 o
        processo principal passava de 10 GB (10/12/2026). Sem ele a seção recalcula os mesmos dados, iguais."""
        estado = dict(self.__dict__)
        estado.pop("_geometria_integracao", None)
        estado.pop("_ei_secante", None)                     # VI.11g4: a rigidez secante guardada, idem
        return estado

    # -- construtores usuais -------------------------------------------------------------------------------
    @classmethod
    def retangular(cls, concreto: Concreto, b: float, h: float, barras=(), **kw) -> "SecaoConcreto":
        """Retângulo b (em x) por h (em y), centrado na origem."""
        c = [(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, h / 2), (-b / 2, h / 2)]
        return cls(concreto, [c], [], list(barras), **kw)

    @classmethod
    def circular(cls, concreto: Concreto, d: float, barras=(), lados: int = 128, **kw) -> "SecaoConcreto":
        """Polígono regular inscrito de `lados` lados com a MESMA ÁREA do círculo (raio corrigido)."""
        r = d / 2.0 * math.sqrt(2.0 * math.pi / (lados * math.sin(2.0 * math.pi / lados)))
        a = np.linspace(0.0, 2.0 * math.pi, lados, endpoint=False)
        return cls(concreto, [np.column_stack([r * np.cos(a), r * np.sin(a)])], [], list(barras), **kw)

    # -- propriedades brutas (só concreto) ------------------------------------------------------------------
    def _aneis(self):
        return list(self.contornos) + list(self.furos)

    @property
    def area(self) -> float:
        return sum(area_assinada(c) for c in self._aneis())

    def momentos_de_area(self) -> tuple[float, float, float, float, float, float]:
        """(A, Sx=∫y, Sy=∫x, Ixx=∫y², Iyy=∫x², Ixy=∫xy) pelo teorema de Green, na origem do sistema."""
        A = Sx = Sy = Ixx = Iyy = Ixy = 0.0
        for c in self._aneis():
            x, y = c[:, 0], c[:, 1]
            x1, y1 = np.roll(x, -1), np.roll(y, -1)
            cr = x * y1 - x1 * y
            A += cr.sum() / 2
            Sy += ((x + x1) * cr).sum() / 6
            Sx += ((y + y1) * cr).sum() / 6
            Iyy += ((x * x + x * x1 + x1 * x1) * cr).sum() / 12
            Ixx += ((y * y + y * y1 + y1 * y1) * cr).sum() / 12
            Ixy += ((x * y1 + 2 * x * y + 2 * x1 * y1 + x1 * y) * cr).sum() / 24
        return A, Sx, Sy, Ixx, Iyy, Ixy

    @property
    def centroide(self) -> tuple[float, float]:
        A, Sx, Sy, *_ = self.momentos_de_area()
        return Sy / A, Sx / A

    @property
    def area_aco(self) -> float:
        return sum(b.area for b in self.barras)

    def extremos(self) -> np.ndarray:
        """Todos os vértices de concreto (para limites de deformação nas fibras extremas)."""
        return np.vstack(self.contornos)

    def fibras_do_limite(self) -> np.ndarray:
        """Pontos em que valem os limites de encurtamento do ELU: os vértices (17.2.2) ou, com `divisoes_malha` na
        seção retangular, os centros dos quadros de canto da malha: vértice − (vértice − centro)/n (D-2626)."""
        v = self.extremos()
        if self.divisoes_malha <= 0 or not self._retangular():
            return v
        c = v.mean(axis=0)
        return c + (v - c) * (1.0 - 1.0 / self.divisoes_malha)

    def _retangular(self) -> bool:
        if len(self.contornos) != 1 or self.furos or len(self.contornos[0]) != 4:
            return False
        lados = np.roll(self.contornos[0], -1, axis=0) - self.contornos[0]
        tol = 1e-9 * float(np.sum(lados * lados))
        return bool(np.all(np.abs(np.sum(lados * np.roll(lados, -1, axis=0), axis=1)) <= tol))

    def contem(self, x, y) -> np.ndarray:
        """Ponto dentro do concreto (regra par-ímpar sobre todos os anéis)."""
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        dentro = np.zeros(np.broadcast(x, y).shape, dtype=bool)
        for c in self._aneis():
            xi, yi = c[:, 0], c[:, 1]
            xj, yj = np.roll(xi, 1), np.roll(yi, 1)
            for a, b_, c_, d in zip(xi, yi, xj, yj):
                cruza = ((b_ > y) != (d > y)) & (x < (c_ - a) * (y - b_) / np.where(d - b_ == 0, 1e-300, d - b_) + a)
                dentro ^= cruza
        return dentro
