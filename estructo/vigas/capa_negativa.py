"""A armadura negativa da capa na viga pré-moldada com engaste na ligação (PRE.11b, D-2928). Sem Qt.

Na face do pilar resistem as barras da capa, em cima, e o concreto da junta grauteada, embaixo: seção retangular da largura da alma, sem
contar mesa de baixo nem aço comprimido, que não atravessa a junta (NBR 6118:2023, 17.2.2; x/d ≤ 0,45, 14.6.4.3). A tração dessas barras
volta à peça pela junta com a capa, da ponta até o momento nulo (NBR 9062:2017, 6.3.3). Unidades: m, kN e MPa; áreas em cm².
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.concreto import ancoragem as anc
from estructo.vigas.peca_etapas import FYD

FCK_GRAUTE = 30.0                   # MPa, o mínimo da junta vertical (NBR 9062:2017, 5.1.2.9)
XD_MAX = 0.45


@dataclass(frozen=True)
class Flexao:
    area: float                     # cm²
    x: float                        # m
    z: float                        # m


def flexao(msd: float, b: float, d: float, fck: float) -> Flexao | None:
    """A armadura simples para `msd` (kN·m, sem sinal); None quando a linha neutra passa de 0,45·d."""
    por_metro = 0.85 * fck / anc.GAMA_C * 1000.0 * b * 0.8              # kN por metro de linha neutra, até C50
    delta = d * d - 1.6 * msd / por_metro
    x = (d - math.sqrt(delta)) / 0.8 if delta >= 0.0 else math.inf
    if x > XD_MAX * d + 1e-9:
        return None
    return Flexao(por_metro * x / (FYD / 10.0), x, d - 0.4 * x)


def tracao_na_ponta(xs, ms, comprimento: float, final: bool, b: float, d: float, fck: float) -> tuple[float, float] | None:
    """(tração das barras da capa na ponta da peça em kN, distância até o momento nulo em m) de um diagrama; None sem momento
    negativo ali. `xs` medidos da ponta inicial. Com o vão inteiro negativo, pela junta passa só a diferença até o menor momento; quando ele
    está na própria ponta, a junta não é pedida desse lado. A distância não passa da outra ponta da peça."""
    if final:
        xs, ms = [comprimento - x for x in reversed(xs)], ms[::-1]
    pontos = list(zip(xs, ms))
    antes = [p for p in pontos if p[0] <= 1e-9]
    depois = [p for p in pontos if p[0] > 1e-9]
    if not depois:
        return None
    # na ponta da peça; se o apoio fica dentro dela, no apoio
    (xa, ma), (xb, mb) = (antes[-1] if antes else depois[0]), depois[0]
    na_ponta = ma + (mb - ma) * (0.0 - xa) / (xb - xa) if antes else ma
    if na_ponta >= 0.0:
        return None
    alem = next((i for i, p in enumerate(depois) if p[0] > comprimento + 1e-9), None)
    if alem is not None:                                                # a junta acaba na outra ponta da peça, e o diagrama segue no pilar
        (x1, m1), (x2, m2) = (depois[alem - 1] if alem else (max(xa, 0.0), na_ponta)), depois[alem]
        depois[alem:] = [(comprimento, m1 + (m2 - m1) * (comprimento - x1) / (x2 - x1))]
    r = flexao(-na_ponta, b, d, fck)
    if r is None:
        return math.inf, 1.0
    x0, m0, melhor = max(xa, 0.0), na_ponta, (na_ponta, max(xa, 0.0))
    for x, m in depois:
        if m >= 0.0:
            return -na_ponta / r.z, x0 + (x - x0) * m0 / (m0 - m)
        if m > melhor[0]:
            melhor = m, x
        x0, m0 = x, m
    menor, onde = melhor
    return ((menor - na_ponta) / r.z, onde) if menor > na_ponta else None


def fracao_no_pilar(posicoes, largura: float, pilar: tuple[float, float]) -> float:
    """A parte das barras que atravessa o pilar. `posicoes`: m, da face esquerda da alma; `pilar`: os dois lados dele, m, a partir do
    eixo da alma. O arranjo é simétrico, e vale o lado pior."""
    def conta(sinal):
        return sum(pilar[0] - 1e-9 <= sinal * (x - largura / 2.0) <= pilar[1] + 1e-9 for x in posicoes)
    return min(conta(1.0), conta(-1.0)) / len(posicoes)
