"""PRE.13c (D-2976): o pino do aparelho de apoio, engastado no consolo e grauteado na bainha da viga. Sem Qt.

Força horizontal que o pino leva (rótula plástica na barra e esmagamento do concreto; Engström, fib Bulletin 43, 8.2; a NBR 9062 não dá
modelo). Com a almofada de espessura t entre as peças, a força entra com excentricidade e = t/2 na face do concreto:

  pressão do concreto na barra: q = 3·fcd·φ; momento máximo onde a força se anula: F·e + F²/(2·q) = Mpl = fyd·φ³/6
  Rd = φ²·√(fcd·fyd)·[√(1 + ε²) − ε], com ε = 3·(e/φ)·√(fcd/fyd)

Perto da ponta do consolo o concreto se rompe antes: eixo a menos de 4·φ da borda não conta; até 6·φ, a resistência entra em proporção
(hipótese da D-2976, com os limites dos ensaios de pinos de viga e pilar pré-moldados; 15WCEE, trabalho 3070).

O pino não soma com o atrito da almofada, 0,1 + 0,6/σ (NBR 9062, 7.2.1): basta um dos dois segurar a viga.
Unidades: kN e m; φ em mm; tensões em MPa."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.concreto import ancoragem as anc

BORDA_MINIMA, BORDA_LIVRE = 4.0, 6.0        # vezes φ, do eixo do pino à ponta do consolo
PERNA = 0.20                                # m, a dobra de baixo, como na obra de referência


@dataclass(frozen=True)
class DadosPino:
    phi: float = 20.0             # mm
    x: float = 0.20               # m, da face do pilar ao eixo
    altura: float = 0.35          # m, acima do topo do consolo
    almofada: float = 0.01        # m, espessura do aparelho de apoio
    lados: tuple[float, float] | None = None      # m, da almofada (na direção do consolo, na largura), para o atrito
    fck: float = 0.0              # MPa, o da viga; 0 = o do consolo


@dataclass(frozen=True)
class ResultadoPino:
    rd: float                     # kN, a força horizontal que o pino resiste
    hd: float                     # kN, a de cálculo
    atrito: float                 # kN, característico, da almofada com a carga permanente
    hk: float                     # kN
    borda: float                  # eixo do pino à ponta, em vezes φ

    @property
    def resiste(self) -> bool:
        return self.hd <= self.rd + 1e-9

    @property
    def ok(self) -> bool:
        return self.resiste or self.hk <= self.atrito + 1e-9


def resistencia(phi: float, fck: float, almofada: float, borda: float = BORDA_LIVRE) -> float:
    """kN; `borda` em vezes φ."""
    if borda < BORDA_MINIMA - 1e-9:
        return 0.0
    d, fcd, fyd = phi / 1000.0, 1000.0 * fck / anc.GAMA_C, 1000.0 * anc.FYK["CA-50"] / anc.GAMA_S
    eps = 3.0 * (almofada / 2) / d * math.sqrt(fcd / fyd)
    return min(borda / BORDA_LIVRE, 1.0) * d * d * math.sqrt(fcd * fyd) * (math.hypot(1.0, eps) - eps)


def atrito(lados, nk: float, nk_permanente: float) -> float:
    """kN: (0,1 + 0,6/σ)·N, com σ da carga toda e N da permanente. Com a tensão permanente abaixo de (1 + a/b) MPa a almofada desliza
    (NBR 9062, 7.2.1.4, como em `consolo.calcular_almofada`), e ele não conta."""
    if not lados or min(lados) <= 0.0 or nk_permanente / (lados[0] * lados[1]) / 1000.0 < 1.0 + lados[0] / lados[1]:
        return 0.0
    return (0.1 + 0.6 / (nk / (lados[0] * lados[1]) / 1000.0)) * nk_permanente


def calcular(p: DadosPino, comprimento: float, fck: float, hd: float, hk: float, nk: float, nk_permanente: float) -> ResultadoPino:
    borda = (comprimento - p.x) * 1000.0 / p.phi
    return ResultadoPino(resistencia(p.phi, min(fck, p.fck or fck), p.almofada, borda), hd,
                         atrito(p.lados, nk, nk_permanente), hk, borda)
