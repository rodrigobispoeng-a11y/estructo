"""Geometria do ferro inteligente (P.3a): pino de dobra mínimo, raio no eixo, comprimento por convenção e massa. Sem Qt.

Pino mínimo (diâmetro interno da curvatura, mm), em múltiplos de ø:
- ganchos e dobras das barras longitudinais: NBR 6118:2023 item 9.4.2.3 (Tabela 9.1): CA-50 5ø (ø<20) e 8ø (ø≥20);
  CA-60 6ø (ø<20). CA-25 (4ø e 5ø) fica fora: o Estructo só usa 50A e 60A (ferros.ACOS).
- estribos: NBR 6118:2023 item 9.4.6.1 (Tabela 9.2): CA-50 3ø (ø≤10), 5ø (10<ø<20), 8ø (ø≥20); CA-60 3ø (ø≤10).
Os múltiplos vieram do SapataCalc (`rules.py`, mesma tabela) e falta conferir no texto da norma (DUVIDAS D-139).

Raio de dobra no eixo: r = D/2 + ø/2. Comprimento (convenção, D-139):
- "eixo": trechos retos do eixo, trocando cada canto de deflexão θ pelo arco: −2·r·tan(θ/2) + r·θ;
- "externas": soma das medidas externas (como na tabela de ferros): eixo poligonal + ø·tan(θ/2) por dobra;
- "simples": comprimento da poligonal do eixo.
Massa: NBR 7480, `ferros.massa_linear` (7850 kg/m³ × π·ø²/4) × comprimento.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.desenho.ferros import ACOS, BITOLAS, massa_linear

USOS = ("longitudinal", "estribo")
CONVENCOES = ("eixo", "externas", "simples")
# múltiplos de ø: (ø<20, ø≥20) para ganchos; (ø≤10, 10<ø<20, ø≥20) para estribos; None = fora da tabela
PINO_GANCHO = {"50A": (5.0, 8.0), "60A": (6.0, None)}
PINO_ESTRIBO = {"50A": (3.0, 5.0, 8.0), "60A": (3.0, None, None)}
_TOL = 1e-9


def pino_minimo(bitola: float, aco: str, uso: str = "longitudinal") -> float | None:
    """Diâmetro mínimo do pino em mm (None quando a tabela não prevê a bitola nesse aço)."""
    if aco not in ACOS:
        raise ValueError("aço deve ser 50A ou 60A")
    if uso == "estribo":
        fatores = PINO_ESTRIBO[aco]
        k = fatores[0] if bitola <= 10.0 + _TOL else (fatores[1] if bitola < 20.0 - _TOL else fatores[2])
    elif uso == "longitudinal":
        fatores = PINO_GANCHO[aco]
        k = fatores[0] if bitola < 20.0 - _TOL else fatores[1]
    else:
        raise ValueError("uso deve ser longitudinal ou estribo")
    return None if k is None else k * bitola


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


@dataclass(frozen=True)
class Barra:
    """Eixo da barra como poligonal (m), bitola nominal (mm), aço, uso e pino (mm; None = o mínimo da norma)."""
    pontos: tuple
    bitola: float
    aco: str
    uso: str = "longitudinal"
    fechada: bool = False
    pino: float | None = None

    def __post_init__(self) -> None:
        if self.aco not in ACOS:
            raise ValueError("aço deve ser 50A ou 60A")
        if self.uso not in USOS:
            raise ValueError("uso deve ser longitudinal ou estribo")
        if not _numero(self.bitola):
            raise ValueError("bitola inválida")
        nominal = next((b for b in BITOLAS[self.aco] if abs(b - self.bitola) < 1e-6), None)
        if nominal is None:
            raise ValueError(f"ø {self.bitola} não é bitola nominal do {self.aco} (NBR 7480)")
        object.__setattr__(self, "bitola", nominal)
        if self.pino is not None and (not _numero(self.pino) or self.pino <= 0):
            raise ValueError("pino deve ser positivo, em mm")
        try:
            pts = tuple((p[0], p[1]) for p in self.pontos if len(p) == 2)
        except TypeError:
            raise ValueError("ponto inválido") from None
        if len(pts) != len(self.pontos) or any(not (_numero(x) and _numero(y)) for x, y in pts):
            raise ValueError("ponto inválido")
        pts = tuple((float(x), float(y)) for x, y in pts)
        minimo = 3 if self.fechada else 2
        if len(pts) < minimo:
            raise ValueError(f"a barra precisa de {minimo} pontos ou mais")
        for a, b in _trechos(pts, self.fechada):
            if math.dist(a, b) < 1e-6:
                raise ValueError("pontos repetidos seguidos")
        object.__setattr__(self, "pontos", pts)
        for th in _deflexoes(pts, self.fechada):
            if th > math.pi - 1e-6:
                raise ValueError("dobra de 180° sem trecho: a barra volta sobre si mesma")


def _trechos(pts, fechada):
    n = len(pts)
    return [(pts[k], pts[(k + 1) % n]) for k in range(n if fechada else n - 1)]


def _deflexoes(pts, fechada) -> list[float]:
    """Ângulo de deflexão em cada vértice dobrado (0 a π), na ordem dos vértices (os das pontas não entram se aberta)."""
    n = len(pts)
    indices = range(n) if fechada else range(1, n - 1)
    saida = []
    for k in indices:
        a, b, c = pts[k - 1], pts[k], pts[(k + 1) % n]
        u = (b[0] - a[0], b[1] - a[1])
        v = (c[0] - b[0], c[1] - b[1])
        cruz = u[0] * v[1] - u[1] * v[0]
        esc = u[0] * v[0] + u[1] * v[1]
        saida.append(abs(math.atan2(cruz, esc)))
    return saida


def pino(b: Barra) -> float | None:
    """Pino adotado em mm: o informado, ou o mínimo da tabela."""
    return b.pino if b.pino is not None else pino_minimo(b.bitola, b.aco, b.uso)


def raio_eixo(b: Barra) -> float:
    """Raio de dobra no eixo da barra, m: D/2 + ø/2."""
    d = pino(b)
    if d is None:
        raise ValueError(f"sem pino mínimo na norma para ø {b.bitola} {b.aco}; informe o pino")
    return (d / 2.0 + b.bitola / 2.0) / 1000.0


def comprimento(b: Barra, convencao: str = "externas") -> float:
    """Comprimento da barra em m na convenção pedida (ver o cabeçalho do módulo)."""
    if convencao not in CONVENCOES:
        raise ValueError("convenção deve ser eixo, externas ou simples")
    total = sum(math.dist(p, q) for p, q in _trechos(b.pontos, b.fechada))
    if convencao == "simples":
        return total
    dobras = [th for th in _deflexoes(b.pontos, b.fechada) if th > 1e-9]
    if convencao == "externas":
        return total + sum(b.bitola / 1000.0 * math.tan(th / 2.0) for th in dobras)
    r = raio_eixo(b)
    return total + sum(-2.0 * r * math.tan(th / 2.0) + r * th for th in dobras)


def massa(b: Barra, convencao: str = "externas") -> float:
    """kg da barra: massa linear nominal (NBR 7480) × comprimento."""
    return massa_linear(b.bitola) * comprimento(b, convencao)


def verificar(b: Barra) -> list[str]:
    """Problemas da barra (vazio = ok): pino abaixo do mínimo ou fora da tabela, trecho reto curto para as dobras."""
    erros = []
    minimo = pino_minimo(b.bitola, b.aco, b.uso)
    if minimo is None:
        erros.append(f"ø {b.bitola:g} {b.aco}: a norma não dá pino mínimo para essa bitola")
    elif b.pino is not None and b.pino < minimo - 1e-9:
        erros.append(f"pino de {b.pino:g} mm abaixo do mínimo de {minimo:g} mm (NBR 6118 9.4)")
    d = pino(b)
    if d is None:
        return erros
    r = (d / 2.0 + b.bitola / 2.0) / 1000.0
    n = len(b.pontos)
    th = _deflexoes(b.pontos, b.fechada)
    # tangente de cada vértice (0 nas pontas da barra aberta)
    tang = [0.0] * n
    for k, t in zip(range(n) if b.fechada else range(1, n - 1), th):
        tang[k] = r * math.tan(t / 2.0)
    for k, (p, q) in enumerate(_trechos(b.pontos, b.fechada)):
        if tang[k] + tang[(k + 1) % n] > math.dist(p, q) + 1e-9:
            erros.append(f"trecho {k + 1} de {math.dist(p, q) * 100:.1f} cm curto para as dobras do pino de {d:g} mm")
    return erros
