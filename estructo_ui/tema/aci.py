"""Amostra visual das cores ACI (índice de cor do AutoCAD) para a tela de camadas CAD (D.2.2).

Não é token de estilo da interface: é a representação aproximada de um dado do arquivo
`LAYERST.DAT` (a cor provável de cada camada, PLANEJAMENTO 13.5). A tela mostra sempre o número
junto da amostra; o que vale é o número.

Paleta padrão do AutoCAD, reconstruída pela regra pública da paleta (sem copiar tabela de
terceiros): 1 a 9 cores fixas; 10 a 249 em 24 matizes de 15 graus, cada um com 5 brilhos e,
nos índices ímpares, saturação pela metade; 250 a 255 cinzas. Arredondamentos podem diferir
de 1 ou 2 unidades dos valores exibidos pelo AutoCAD — por isso "aproximada".
"""
from __future__ import annotations

import colorsys

ACI_MIN, ACI_MAX = 1, 255

_FIXAS: dict[int, tuple[int, int, int]] = {
    1: (255, 0, 0), 2: (255, 255, 0), 3: (0, 255, 0), 4: (0, 255, 255), 5: (0, 0, 255),
    6: (255, 0, 255), 7: (255, 255, 255), 8: (128, 128, 128), 9: (192, 192, 192),
}
_NOMES: dict[int, str] = {
    1: "vermelho", 2: "amarelo", 3: "verde", 4: "ciano", 5: "azul", 6: "magenta", 7: "branco/preto",
    8: "cinza escuro", 9: "cinza claro",
}
_BRILHOS = (1.0, 0.8, 0.6, 0.5, 0.3)
_CINZAS = (51, 91, 132, 173, 214, 255)
# A cor 7 aparece preta em fundo claro e branca em fundo escuro: a amostra mostra as duas metades.
PRETO_ACI_7 = "#000000"
BRANCO_ACI_7 = "#FFFFFF"


def rgb_aci(indice: int) -> tuple[int, int, int]:
    """RGB aproximado do índice ACI (1 a 255)."""
    if not isinstance(indice, int) or isinstance(indice, bool) or not ACI_MIN <= indice <= ACI_MAX:
        raise ValueError(f"índice ACI fora de {ACI_MIN} a {ACI_MAX}: {indice!r}")
    if indice in _FIXAS:
        return _FIXAS[indice]
    if indice >= 250:
        g = _CINZAS[indice - 250]
        return (g, g, g)
    matiz = (indice // 10 - 1) * 15 / 360
    resto = indice % 10
    brilho = _BRILHOS[resto // 2]
    saturacao = 1.0 if resto % 2 == 0 else 0.5
    r, g, b = colorsys.hsv_to_rgb(matiz, saturacao, brilho)
    return (int(r * 255), int(g * 255), int(b * 255))


def hex_aci(indice: int) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb_aci(indice))


def texto_aci(indice: int) -> str:
    """Número e, para as cores com nome, o nome (estado nunca só por cor)."""
    nome = _NOMES.get(indice)
    return f"{indice} ({nome})" if nome else str(indice)


__all__ = ["rgb_aci", "hex_aci", "texto_aci", "PRETO_ACI_7", "BRANCO_ACI_7", "ACI_MIN", "ACI_MAX"]
