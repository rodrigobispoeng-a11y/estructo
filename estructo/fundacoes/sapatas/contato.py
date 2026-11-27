"""P.6i3d1: contato rígido unilateral da sapata retangular e verificações do solo. Sem Qt; kN, m, kPa.

Modelo (o do SapataCalc, `sapcalc/contact.py`, mesmo autor): base rígida sobre o solo que só comprime; a pressão é afim
no trecho em contato, q(x, y) = max(0, a + b·x + c·y), com origem no centro da base, x ao longo de B e y ao longo de L.
Os coeficientes saem do equilíbrio com a resultante (N, e as excentricidades ex, ey):
    ∫q dA = N,   ∫q·x dA = N·ex,   ∫q·y dA = N·ey,
integrados exatamente sobre o polígono em contato (fórmulas de Green para os momentos de área de um polígono) e
resolvidos por Newton com busca linear, como no SapataCalc. Com a resultante no núcleo central a base fica toda
comprimida e o resultado é a fórmula da flexão composta, q = N/A·(1 ± 6·ex/B ± 6·ey/L).

Verificações (NBR 6122:2022):
- área comprimida mínima, 7.6.2: 2/3 da área da base nas combinações características e 50 % nas de cálculo;
- pressão de borda × tensão admissível nas combinações características, com até +15 % quando o vento é a ação
  variável principal (6.3.2). A majoração de
  +30 % (galpões, torres, reservatórios) e a de 6.3.3 não são aplicadas (a favor da segurança).
"""
from __future__ import annotations

import math
import numbers
from dataclasses import dataclass

import numpy as np

QUADRADO = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))     # base normalizada: x' = 2x/B, y' = 2y/L
AREA_MINIMA = {"característica": 2 / 3, "cálculo": 0.5}           # NBR 6122:2022, 7.6.2
FATOR_VENTO = 1.15                                                 # NBR 6122:2022, 6.3.2


def _arestas(pontos):
    return zip(pontos, pontos[1:] + pontos[:1])


def momentos(pontos) -> tuple[float, ...]:
    """(A, ∫x, ∫y, ∫x², ∫xy, ∫y²) do polígono, exatos pelo teorema de Green; sinal positivo qualquer que seja o
    sentido."""
    s = [0.0] * 6
    for (x, y), (u, v) in _arestas(list(pontos)):
        k = x * v - u * y
        termos = (k / 2, (x + u) * k / 6, (y + v) * k / 6, (x * x + x * u + u * u) * k / 12,
                  (2 * x * y + x * v + u * y + 2 * u * v) * k / 24, (y * y + y * v + v * v) * k / 12)
        s = [a + t for a, t in zip(s, termos)]
    return tuple(-a for a in s) if s[0] < 0 else tuple(s)


def recortar(pontos, coef) -> list[tuple[float, float]]:
    """Parte do polígono convexo em que a + b·x + c·y ≥ 0 (Sutherland e Hodgman, 1974)."""
    a, b, c = coef
    saida = []
    for p, q in _arestas(list(pontos)):
        fp, fq = a + b * p[0] + c * p[1], a + b * q[0] + c * q[1]
        if fp >= 0:
            saida.append(p)
        if (fp >= 0) != (fq >= 0):
            t = fp / (fp - fq)
            saida.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return saida


def _integrar(coef):
    poli = recortar(QUADRADO, coef)
    A, x, y, xx, xy, yy = momentos(poli) if len(poli) >= 3 else (0.0,) * 6
    J = np.array([[A, x, y], [x, xx, xy], [y, xy, yy]])
    return J @ np.asarray(coef), J, poli


@dataclass(frozen=True)
class Contato:
    a: float                  # kPa
    b: float                  # kPa/m
    c: float                  # kPa/m
    B: float
    L: float
    N: float
    ex: float
    ey: float
    fracao: float             # área em contato / B·L
    qmax: float               # kPa
    qmin: float
    poligono: tuple           # trecho em contato (m)
    residuo: float

    def pressao(self, x, y):
        return np.maximum(0.0, self.a + self.b * np.asarray(x) + self.c * np.asarray(y))


def resolver(B: float, L: float, N: float, ex: float, ey: float) -> Contato:
    """Pressões na base B × L para a resultante N (kN, compressão positiva) com excentricidades ex, ey (m). ValueError
    com tração, medida não positiva ou resultante fora da base (sem contato de área positiva)."""
    if any(isinstance(v, bool) or not isinstance(v, numbers.Real) or not math.isfinite(v) for v in (B, L, N, ex, ey)):
        raise ValueError("contato: entradas devem ser números finitos")
    B, L, N, ex, ey = (float(v) for v in (B, L, N, ex, ey))
    if B <= 0 or L <= 0 or N <= 0:
        raise ValueError("contato: B, L e N devem ser positivos (a base não resiste a tração)")
    u, v = 2 * ex / B, 2 * ey / L
    if abs(u) >= 1 or abs(v) >= 1:
        raise ValueError("contato: resultante fora da base ou na borda; não há área comprimida")
    # na base normalizada (área 4, x', y' ∈ [−1, 1]) com q' = q/q0, q0 = N/(B·L): ∫q' = 4, ∫q'x' = 4u, ∫q'y' = 4v
    alvo = np.array([4.0, 4 * u, 4 * v])
    coef = np.array([1.0, 3 * u, 3 * v])                 # a solução elástica (base toda comprimida) como partida
    residuo = math.inf
    for _ in range(100):
        forca, J, _p = _integrar(coef)
        residuo = float(np.linalg.norm(forca - alvo, ord=np.inf) / 4)
        if residuo < 1e-10:                              # o critério do SapataCalc (perto da borda, 1e-12 estagna)
            break
        try:
            passo = np.linalg.solve(J, alvo - forca)
        except np.linalg.LinAlgError as erro:
            raise ValueError("contato: sistema singular") from erro
        base = np.linalg.norm(forca - alvo)
        for k in range(40):
            candidato = coef + passo * 0.5 ** k
            if np.linalg.norm(_integrar(candidato)[0] - alvo) < base:
                coef = candidato
                break
        else:
            raise ValueError("contato: a busca não convergiu")
    else:
        raise ValueError("contato: limite de iterações")
    poli = recortar(QUADRADO, coef)
    q0 = N / (B * L)
    a, b, c = float(coef[0] * q0), float(coef[1] * q0 * 2 / B), float(coef[2] * q0 * 2 / L)
    cantos = [max(0.0, a + b * x * B / 2 + c * y * L / 2) for x, y in QUADRADO]
    fracao = min(1.0, momentos(poli)[0] / 4)
    return Contato(a, b, c, B, L, N, ex, ey, fracao, max(cantos), min(cantos),
                   tuple((x * B / 2, y * L / 2) for x, y in poli), residuo)


@dataclass(frozen=True)
class Verificacao:
    nome: str
    atende: bool | None       # None: não verificado (falta dado)
    valor: float | None
    limite: float | None
    fonte: str


def verificar_area(contato: Contato, natureza: str) -> Verificacao:
    """Área comprimida ≥ 2/3 (característica) ou 50 % (cálculo) da base (NBR 6122:2022, 7.6.2)."""
    if natureza not in AREA_MINIMA:
        raise ValueError(f"natureza da combinação desconhecida ({natureza})")
    minimo = AREA_MINIMA[natureza]
    return Verificacao("Área comprimida mínima", bool(contato.fracao >= minimo - 1e-9), float(contato.fracao), minimo,
                       "NBR 6122:2022, 7.6.2")


def verificar_pressao(contato: Contato, tensao_admissivel: float | None, vento_principal: bool = False,
                      natureza: str = "característica") -> Verificacao:
    """σmax ≤ σadm (kPa; a tensão admissível vale nas combinações características, NBR 6122:2022, 7.6.2), com σadm ×
    1,15 quando o vento é a ação variável principal (6.3.2). Sem σadm: não verificado; fora das características: não
    se aplica (atende None), como no SapataCalc."""
    if natureza not in AREA_MINIMA:
        raise ValueError(f"natureza da combinação desconhecida ({natureza})")
    fonte = "NBR 6122:2022, 7.6.2" + ("; 6.3.2" if vento_principal else "")
    if tensao_admissivel is None or natureza != "característica":
        return Verificacao("Pressão de borda × σadm", None, contato.qmax, None, fonte)
    limite = float(tensao_admissivel) * (FATOR_VENTO if vento_principal else 1.0)
    return Verificacao("Pressão de borda × σadm", bool(contato.qmax <= limite + 1e-9), float(contato.qmax), limite,
                      fonte)
