"""Cabeça do tirante de barra em tamanho real (pedido do Eng. Rodrigo, 28/11/2026: «faça o detalhe da placa de ancoragem
do tirante, da porca etc. em tamanho real; considere tirantes DYWIDAG ou INCOTEP»). Sem Qt.

Medidas da barra DYWIDAG WR (rosca contínua) e dos acessórios pela avaliação técnica europeia ETA-05/0123, na tabela
«Geometrical characteristics of accessories» do folheto DSI «DYWIDAG Prestressing Systems using Bars» (EMEA): porca de
ancoragem abaulada 2099 (comprimento e medida entre faces do sextavado), placa quadrada maciça 2011 (lado e espessura),
bainha corrugada 4061 (diâmetro externo, usada como tubo de proteção da cabeça) e a ponta mínima da barra além da porca
na ancoragem ativa. O diâmetro máximo da rosca vem da folha de dados DSI «WR & E Threadbar».

A barra escolhida é a menor da tabela com área de aço ≥ a do tirante (A_s da linha, mm²); acima da maior, a maior (com
aviso). INCOTEP: sem catálogo no projeto ainda; usa as mesmas medidas (hipótese registrada na D-720).
"""
from __future__ import annotations

from dataclasses import dataclass

SISTEMAS = ("DYWIDAG", "INCOTEP")
SISTEMA_PADRAO = "DYWIDAG"


@dataclass(frozen=True)
class CabecaBarra:
    """Medidas (m) da barra e da cabeça do tirante."""
    sistema: str
    nome: str                  # «32 WR»
    d_nominal: float           # diâmetro nominal da barra
    d_rosca: float             # diâmetro máximo da rosca
    area: float                # mm²
    porca_l: float             # comprimento da porca de ancoragem abaulada (2099)
    porca_af: float            # medida entre faces do sextavado da porca
    placa_l: float             # lado da placa quadrada maciça (2011)
    placa_e: float             # espessura da placa
    tubo_d: float              # diâmetro externo do tubo de proteção (bainha corrugada 4061)
    ponta: float               # ponta mínima da barra além da porca (ancoragem ativa)


# ETA-05/0123 (DSI, «DYWIDAG Prestressing Systems using Bars», tabela dos acessórios), em mm:
# nome, Ø nominal, Ø rosca (folha WR & E), área, porca 2099 L, porca A/F, placa 2011 W=L, placa T, bainha 4061 Øext, ponta
_DYWIDAG = (
    ("26 WR", 26.5, 30.5, 552, 75, 50, 150, 35, 43, 75),
    ("32 WR", 32.0, 36.3, 804, 90, 60, 180, 40, 49, 90),
    ("36 WR", 36.0, 41.4, 1018, 100, 65, 200, 45, 56, 100),
    ("40 WR", 40.0, 45.3, 1257, 115, 70, 220, 45, 60, 115),
    ("47 WR", 47.0, 53.0, 1735, 135, 80, 260, 50, 70, 135),
)


def tabela(sistema: str = SISTEMA_PADRAO) -> list[CabecaBarra]:
    mm = 0.001
    return [CabecaBarra(sistema, n, dn * mm, dr * mm, float(a), pl * mm, af * mm, w * mm, t * mm, tb * mm, p * mm)
            for n, dn, dr, a, pl, af, w, t, tb, p in _DYWIDAG]


def cabeca(area_mm2: float | None, sistema: str = SISTEMA_PADRAO) -> tuple[CabecaBarra, list[str]]:
    """A barra e a cabeça do tirante de área `area_mm2` (None: a 32 WR, a mais comum). Devolve (cabeça, avisos)."""
    t = tabela(sistema)
    avisos = []
    if sistema not in SISTEMAS:
        avisos.append(f"sistema de tirante «{sistema}» desconhecido: medidas da DYWIDAG")
    elif sistema != "DYWIDAG":
        avisos.append(f"{sistema}: sem catálogo no projeto; cabeça com as medidas da DYWIDAG (D-720, hipótese)")
    if area_mm2 is None:
        return next(c for c in t if c.nome == "32 WR"), avisos
    for c in t:
        if c.area >= float(area_mm2) - 1e-6:
            return c, avisos
    avisos.append(f"área do tirante {area_mm2:.0f} mm² acima da maior barra da tabela ({t[-1].nome})")
    return t[-1], avisos
