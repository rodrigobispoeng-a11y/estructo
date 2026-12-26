"""Simbologia das furações da estrutura metálica, como nas pranchas de fabricação do escritório: cada diâmetro de furo tem o seu desenho dentro do círculo.
Ponto único do símbolo e do quadro: o detalhe da ligação e as pranchas de fabricação leem daqui. Só geometria, sem unidade de papel."""
from __future__ import annotations

import math
from dataclasses import dataclass

TITULO = "Simbologia das Furações"


@dataclass(frozen=True)
class Simbolo:
    furo: float                                             # mm, o do quadro
    parafuso: str
    ate: float                                              # mm, o maior furo que leva este símbolo: o meio até o seguinte
    cheio: tuple[float, float] | None = None                # graus, o setor preenchido
    cruz: bool = True
    diagonal: bool = False


SIMBOLOS = (Simbolo(15, '1/2"', 16.5), Simbolo(18, '5/8"', 19.5, (-90, 90)), Simbolo(21, '3/4"', 22.5, (0, 180)),
            Simbolo(24, '7/8"', 25.25, diagonal=True), Simbolo(27, '1"', 28.5, (-90, 0), cruz=False))
SO_CRUZ = Simbolo(0, "", math.inf)                          # maior que os do quadro: círculo aberto, com o diâmetro escrito ao lado
MENOR = 13.0                                                # mm; abaixo disso também é aberto, com o diâmetro


def simbolo(d: float) -> Simbolo:
    """O símbolo do furo de `d` mm."""
    return next((s for s in SIMBOLOS if MENOR <= d <= s.ate), SO_CRUZ)


def tracos(s: Simbolo, c: tuple[float, float], r: float) -> tuple[list, list]:
    """(linhas, contorno do setor cheio ou vazio) do símbolo no círculo de centro `c` e raio `r`; o círculo é de quem desenha."""
    x, y = c
    a, b = 1.6 * r, 1.15 * r
    linhas = [((x - a, y), (x + a, y)), ((x, y - a), (x, y + a))] if s.cruz else []
    if s.diagonal:
        linhas.append(((x - b, y - b), (x + b, y + b)))
    if s.cheio is None:
        return linhas, []
    g0, g1 = s.cheio
    n = round((g1 - g0) / 15)
    arco = [(x + r * math.cos(math.radians(g0 + (g1 - g0) * k / n)), y + r * math.sin(math.radians(g0 + (g1 - g0) * k / n))) for k in range(n + 1)]
    return linhas, arco if g1 - g0 == 180 else [(x, y), *arco]


def quadro(usados: list[tuple[float, str]]) -> list[tuple[Simbolo, float, str]]:
    """As células do quadro, por diâmetro: (símbolo, furo em mm, nome do parafuso). `usados` são os furos do desenho; onde não há nenhum da faixa fica o de sempre."""
    r = [(simbolo(d), d, nome) for d, nome in dict.fromkeys(usados)]
    r += [(s, s.furo, s.parafuso) for s in SIMBOLOS if s not in [x[0] for x in r]]
    return sorted(r, key=lambda x: x[1])
