"""As alças da viga pré-moldada e o tombamento lateral no içamento (PRE.11d, D-2970). Sem Qt.

A peça suspensa gira em torno da reta que passa pelas duas alças. O centro de gravidade nunca fica exatamente embaixo dela: a peça inclina
um pouco, o peso ganha uma parcela na direção da menor inércia, a flecha lateral afasta mais o centro e a inclinação cresce, até o equilíbrio
ou até a peça tombar. Método de R. F. Mast, «Lateral Stability of Long Prestressed Concrete Beams», PCI Journal, parte 1 (jan.–fev. 1989) e
parte 2 (jan.–fev. 1993). Unidades: m, kN e MPa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.concreto.alca_icamento import Alca
from estructo.geometria.secoes import _poligono
from estructo.pilares import peca_unica as pu

SEGURANCA = 1.5                                     # Mast, parte 2: contra a ruína
RIGIDEZ = 0.5                                       # NBR 9062: rigidez secante da viga armada
LINEARIDADE = 1.0 / 1000.0                          # NBR 9062, tabela 2
POSICAO_DO_INSERTO = 0.015                          # m, NBR 9062, 5.2.2.5
INCLINACAO_MAXIMA = 0.2                             # rad, até onde vale a conta com ângulos pequenos (Mast, parte 1)
PASSO, MAIS_LONGE = 0.05, 0.30                      # m e fração do comprimento, na procura de outra posição


@dataclass(frozen=True)
class Tombamento:
    altura: float                   # m, do centro de gravidade à face de cima, onde fica o eixo das alças
    flecha: float                   # m, a do centro de gravidade com o peso todo de lado
    excentricidade: float           # m, do centro de gravidade ao eixo das alças
    maxima: float                   # rad, a inclinação que esgota a seção

    @property
    def inclinacao(self) -> float:
        """rad, no equilíbrio; infinita quando a peça tomba."""
        folga = self.altura - self.flecha
        return self.excentricidade / folga if folga > 0.0 else math.inf

    @property
    def fs(self) -> float:
        """Momento que endireita a peça sobre o que a tomba, na inclinação máxima (Mast, parte 2)."""
        return self.altura * self.maxima / (self.flecha * self.maxima + self.excentricidade)


@dataclass(frozen=True)
class Icamento:
    """O resultado de uma peça, no menor fck entre o saque e o levantamento."""
    alca: float
    comprimento: float
    fck: float
    msd: tuple[float, float]        # kN·m, (na alça, no meio), de cálculo
    mrd: tuple[float, float]
    lateral: Tombamento
    fora_do_centro: float           # m, do eixo das alças ao centro de gravidade da peça, sem as tolerâncias
    esbelta: str | None             # os limites da NBR 9062 que ela passa; None quando a norma dispensa a conta
    origem: str = ""                # de onde veio a posição das alças
    outra: float | None = None      # m, a posição mais perto da escolhida que atende, quando ela não atende
    dispositivo: Alca | None = None  # PRE.23g: a barra de cada alça
    sem_dispositivo: str = ""       # por que nenhuma barra lisa serve

    @property
    def atende(self) -> bool:
        return self.lateral.fs >= SEGURANCA - 1e-9

    @property
    def dispensa(self) -> bool:
        """A norma dispensa a peça pouco esbelta; as alças fora do centro de gravidade pedem a conta mesmo assim."""
        return self.esbelta is None and self.fora_do_centro < 0.005


def flecha_lateral(peso: float, comprimento: float, alca: float, ei: float) -> float:
    """m, a flecha média da peça com o peso todo aplicado de lado, medida das alças (Mast, parte 1, equação 8). `ei` em kN·m²."""
    a, l1 = alca, comprimento - 2.0 * alca
    return peso / (12.0 * ei * comprimento) * (l1 ** 5 / 10.0 - a ** 2 * l1 ** 3 + 3.0 * a ** 4 * l1 + 1.2 * a ** 5)


def parte_da_curvatura(comprimento: float, alca: float) -> float:
    """Quanto da falta de linearidade vira afastamento do centro de gravidade (Mast, parte 2)."""
    return abs(((comprimento - 2.0 * alca) / comprimento) ** 2 - 1.0 / 3.0)


def tombar(contorno, comprimento: float, alca: float, peso: float, fck: float, dinamico: float, fora_do_centro: float, mrd, mrd_lateral: float) -> Tombamento:
    """`mrd`: (na alça, no meio), kN·m; `mrd_lateral`: o da flexão de lado. A inclinação máxima é a da interação linear entre as duas flexões, a favor
    da segurança. O peso leva o coeficiente dinâmico, sem o γf, que a segurança de 1,5 substitui."""
    _area, _u, centro, em_v, em_u, produto = _poligono(list(contorno))
    menor = (em_v + em_u) / 2.0 - math.hypot((em_v - em_u) / 2.0, produto)      # a principal: a seção em L gira
    e = RIGIDEZ * pu.modulo_da_fase(fck) * 1000.0
    # na seção sem simetria, o peso na vertical também flete a peça de lado
    pelo_produto = (flecha_lateral(dinamico * peso, comprimento, alca, e * (em_v * em_u - produto ** 2) / abs(produto))
                    if abs(produto) > 1e-9 else 0.0)
    maxima = INCLINACAO_MAXIMA
    for m, mr in zip(pu.momentos_no_saque(dinamico * peso, comprimento, alca), mrd):
        if m > 0.0:
            maxima = min(maxima, max(1.0 - m / mr, 0.0) * mrd_lateral / m)
    excentricidade = (fora_do_centro + LINEARIDADE * comprimento * parte_da_curvatura(comprimento, alca) + POSICAO_DO_INSERTO
                      + abs(pelo_produto))
    return Tombamento(max(v for _u, v in contorno) - centro, flecha_lateral(dinamico * peso, comprimento, alca, e * menor), excentricidade, maxima)


def avisos(r: Icamento) -> list[str]:
    if r.atende or r.dispensa:
        return []

    def n(v, casas=2):
        return f"{v:.{casas}f}".replace(".", ",")
    motivo = []
    if r.esbelta:
        motivo.append(f"peça esbelta no içamento, {r.esbelta}")
    if r.fora_do_centro >= 0.005:
        motivo.append(f"alças a {n(r.fora_do_centro * 100, 1)} cm do centro de gravidade da peça")
    saida = (f"com as alças a {r.outra * 100:.0f} cm das pontas, atende" if r.outra is not None
             else "alargue a peça em cima, trave a peça ou use balancim com mais pontos")
    return [f"{'; '.join(motivo)}: segurança ao tombamento lateral de {n(r.lateral.fs)}, menor que {n(SEGURANCA, 1)}; {saida}"]
