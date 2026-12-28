"""MET.39b: o esticador (manilhão) forjado do tirante de barra redonda, com abertura de 6" (152 mm). Sem Qt.

Medidas e massas da tabela de esticadores do AISC Manual, parte 15, para o corpo da ASTM F1145 (D-4303). O corpo é um quadro: duas cabeças com rosca,
uma direita e outra esquerda, e duas barras entre elas."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.modelo import cabos

ACO = "ASTM F1145"
ABERTURA = 152.4                 # mm, entre as cabeças
VAO = ABERTURA / 2               # mm, entre as pontas das duas barras na montagem: elas ainda se aproximam ou se afastam metade disso cada uma
FOLGA_NA_JANELA = 3.0            # mm, a mais que o diâmetro da barra
DENSIDADE = 7.85e-6              # kg/mm³
LIBRA, POLEGADA = 0.45359237, 25.4
DIREITA, ESQUERDA = "DIREITA", "ESQUERDA"


@dataclass(frozen=True)
class Esticador:
    """Em mm e kg."""
    d: float
    cabeca: float                # o comprimento roscado de cada cabeça
    grossura: float              # da cabeça, na direção em que o corpo é mais fino
    largura: float
    massa: float

    @property
    def comprimento(self) -> float:
        return ABERTURA + 2 * self.cabeca

    @property
    def rosca(self) -> float:
        """mm, em cada barra, de 10 em 10: com o esticador todo apertado, as pontas se encontram no meio e ainda sobra rosca fora da cabeça."""
        return 10.0 * math.ceil((self.comprimento / 2 + 5.0) / 10.0)

    @property
    def janela(self) -> float:
        """A largura do vão entre as duas barras do corpo."""
        return self.d + FOLGA_NA_JANELA

    @property
    def cheio(self) -> float:
        """A massa da tabela sobre a do quadro desenhado, que é de cantos vivos. A janela tem as pontas redondas."""
        r = self.janela / 2
        vao = self.janela * (ABERTURA - self.janela) + math.pi * r * r
        return self.massa / ((self.comprimento * self.largura - vao) * self.grossura * DENSIDADE)


def _linha(d: float, cabeca: float, grossura: float, largura: float, libras: float) -> Esticador:
    return Esticador(d, *(round(x * POLEGADA, 1) for x in (cabeca, grossura, largura)), round(libras * LIBRA, 2))


# diâmetro da barra → em polegadas e libras; a massa do de 3/8" é a do volume dele na proporção do de 1/2" (D-4303)
ESTICADORES = {
    '3/8"': _linha(9.5, 9 / 16, 9 / 16, 1 + 1 / 32, 0.37),
    '1/2"': _linha(12.7, 25 / 32, 11 / 16, 1 + 5 / 16, 0.65),
    '5/8"': _linha(15.9, 15 / 16, 13 / 16, 1.5, 0.98),
    '3/4"': _linha(19.05, 1 + 1 / 16, 15 / 16, 1 + 23 / 32, 1.45),
    '7/8"': _linha(22.2, 1 + 5 / 16, 1 + 3 / 32, 1.875, 1.85),
    '1"': _linha(25.4, 1 + 7 / 16, 1 + 9 / 32, 2 + 1 / 32, 2.60),
    '1 1/4"': _linha(31.8, 1 + 9 / 16, 1 + 9 / 16, 2 + 17 / 32, 4.00),
    '1 1/2"': _linha(38.1, 1 + 7 / 8, 1 + 27 / 32, 3 + 1 / 32, 6.15),
}


def do_perfil(perfil: str) -> str:
    """O nome em `ESTICADORES` para a barra redonda «Ø 3/4"»; vazio nos outros perfis."""
    nome = perfil.removeprefix("Ø ")
    return nome if perfil != nome and nome in ESTICADORES else ""


def prefixo(nome: str) -> str:
    do_cabo = cabos.pecas().get(nome)
    return do_cabo.prefixo if do_cabo else "ES"


def cheio(nome: str) -> float:
    return (cabos.pecas().get(nome) or ESTICADORES[nome]).cheio


def rosca(meio, centro, sobe) -> str:
    """A do pedaço de barra com este meio: direita no de baixo do esticador e esquerda no de cima. `sobe`: a direção da barra, de baixo para cima."""
    return ESQUERDA if sum((a - b) * c for a, b, c in zip(meio, centro, sobe)) > 0 else DIREITA


def texto(nome: str) -> str:
    """Da peça comprada pronta que uma chapa do modelo representa: o esticador da barra redonda ou, pelo nome em `cabos.pecas`, a peça do cabo."""
    if do_cabo := cabos.pecas().get(nome):
        return do_cabo.nome
    return f"Esticador Ø {nome}, abertura 6\""
