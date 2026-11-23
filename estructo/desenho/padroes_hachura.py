"""Padrões de hachura de CAD (pedido do Eng. Rodrigo, 22/11/2026 20h49 Cuiabá): «os tipos de hachura devem ser de vários
padrões disponíveis: sólida, linhas inclinadas, concreto, areia, madeira (iguais às hachuras do CAD)». Sem Qt.

Cada padrão do Estructo aponta para um padrão do arquivo de padrões do AutoCAD em mm (``acadiso.pat``, o mesmo que o
ezdxf traz em `ezdxf.tools.pattern.ISO_PATTERN`) com o ângulo e a escala de papel. A tela traça as mesmas linhas que o
CAD traça (`segmentos`, pelo `ezdxf.render.hatching`), na escala da vista; o DXF grava o padrão pelo nome, com a mesma
escala (`escala_dxf`).

Escala de papel: o padrão do ``acadiso.pat`` desenhado com o fator `ESCALA_PAPEL` fica com o tamanho, em mm de papel,
que se usa nas pranchas (as linhas na escala 1 do CAD, como o DXF dos detalhes já gravava desde 16/11/2026; Terra e
Solo como na Q.9g2 e no muro; concreto e areia com os agregados de 1 a 3 mm). No modelo (m), o fator vira ``ESCALA_PAPEL × escala da vista / 1000``.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from functools import lru_cache

Ponto = tuple[float, float]

# nome no Estructo → (padrão do acadiso.pat, ângulo em graus, fator de escala no papel)
PADROES_CAD: dict[str, tuple[str, float, float]] = {
    "Sólida": ("SOLID", 0.0, 1.0),
    "Diagonal": ("ANSI31", 0.0, 1.0),       # linhas inclinadas a 45°, 3,175 mm entre elas (o ANSI31 do CAD)
    "Diagonal invertida": ("ANSI31", 90.0, 1.0),
    "Cruzada": ("NET", 0.0, 1.0),
    "Cruzada diagonal": ("ANSI37", 0.0, 1.0),
    "Horizontal": ("LINE", 0.0, 1.0),
    "Vertical": ("LINE", 90.0, 1.0),
    "Pontilhada": ("DOTS", 0.0, 1.0),
    "Concreto": ("AR-CONC", 0.0, 0.04),
    "Areia": ("AR-SAND", 0.0, 0.05),
    "Madeira": ("WOOD1", 0.0, 0.25),
    "Terra": ("EARTH", 45.0, 0.5),                     # Q.9g2: o EARTH do FundaCalc
    "Solo": ("EARTH", 45.0, 1.5),                      # 16/11/2026: o aterro do muro, três vezes maior
    "Brita": ("GRAVEL", 0.0, 0.3),
    "Tijolo": ("AR-B816", 0.0, 0.02),
    "Aço": ("STEEL", 0.0, 0.5),
    "Isolamento": ("INSUL", 0.0, 0.5),
}
# a ordem da lista na janela: as do pedido primeiro
ORDEM = ("Sólida", "Diagonal", "Diagonal invertida", "Cruzada diagonal", "Cruzada", "Concreto", "Areia", "Madeira",
         "Terra", "Solo", "Brita", "Tijolo", "Aço", "Isolamento", "Horizontal", "Vertical", "Pontilhada")
ROTULOS = {"Diagonal": "Linhas inclinadas", "Diagonal invertida": "Linhas inclinadas (invertidas)",
           "Cruzada diagonal": "Linhas inclinadas cruzadas", "Cruzada": "Quadriculada"}
MAX_SEGMENTOS = 20000                                   # padrão denso demais na escala: a tela desiste (fica cheia)
PONTO_MM = 0.15                                         # o ponto do padrão (traço de comprimento zero) na tela


def rotulo(nome: str) -> str:
    """«Linhas inclinadas (ANSI31)», o nome do pedido e o padrão do CAD."""
    cad = PADROES_CAD.get(nome, ("", 0.0, 1.0))[0]
    return f"{ROTULOS.get(nome, nome)} ({cad})" if cad else ROTULOS.get(nome, nome)


def escala_dxf(nome: str, escala_vista: float, metros_por_unidade: float) -> float:
    """Fator do padrão no HATCH do DXF: `ESCALA_PAPEL` mm de papel × escala da vista, nas unidades do desenho."""
    return PADROES_CAD[nome][2] * escala_vista * 0.001 / metros_por_unidade


@lru_cache(maxsize=1)
def _documento():
    import ezdxf
    return ezdxf.new()


def segmentos(poligono: Sequence[Ponto], nome: str, escala_vista: float, escala: float = 1.0,
              angulo: float = 0.0) -> list[tuple[Ponto, Ponto]]:
    """`escala` multiplica a do padrão e `angulo` (graus) gira o padrão (22/11/2026 21h01: hachura personalizável)."""
    return list(_segmentos(tuple((float(x), float(y)) for x, y in poligono), nome, float(escala_vista),
                           float(escala), float(angulo)))


@lru_cache(maxsize=512)
def _segmentos(poligono: tuple[Ponto, ...], nome: str, escala_vista: float, escala: float = 1.0,
               giro: float = 0.0) -> tuple[tuple[Ponto, Ponto], ...]:
    """As linhas do padrão dentro do polígono, em m do modelo (o que o CAD traça na mesma escala). Sólida ou padrão
    desconhecido: nenhuma (a região é cheia). Padrão denso demais: nenhuma também."""
    if nome not in PADROES_CAD or nome == "Sólida" or len(poligono) < 3 or escala_vista <= 0 or escala <= 0:
        return ()
    from ezdxf.render import hatching
    cad, angulo, fator = PADROES_CAD[nome]
    msp = _documento().modelspace()
    h = msp.add_hatch()
    try:
        h.paths.add_polyline_path(list(poligono), is_closed=True)
        h.set_pattern_fill(cad, scale=fator * escala * escala_vista / 1000.0, angle=angulo + giro)
        ponto = PONTO_MM * escala_vista / 1000.0
        saida: list[tuple[Ponto, Ponto]] = []
        try:
            for a, b in hatching.hatch_entity(h, jiggle_origin=False):
                if math.dist((a.x, a.y), (b.x, b.y)) < 1e-9:       # ponto do padrão: um traço curtinho
                    saida.append(((a.x - ponto / 2, a.y), (a.x + ponto / 2, a.y)))
                else:
                    saida.append(((a.x, a.y), (b.x, b.y)))
                if len(saida) > MAX_SEGMENTOS:
                    return ()
        except hatching.HatchingError:
            return ()
        return tuple(saida)
    finally:
        msp.delete_entity(h)
