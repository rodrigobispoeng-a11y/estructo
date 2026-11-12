"""Distribuição do ferro inteligente (P.3c): faixa de distribuição (quantidade pelo espaçamento), trechos de
espaçamento variável, ferro corrido com emendas e ferro variável (comprimento crescendo ao longo da faixa). Sem Qt.

Quantidade numa faixa de comprimento L com espaçamento s: barras nas duas pontas e espaçamento real ≤ s,
n = teto(L/s) + 1 (hipótese D-141; o TQS escreve "9 N5 c/18" com o espaçamento nominal). O comprimento da emenda do
corrido é dado (o cálculo do traspasse, NBR 6118 9.5.2, fica para o dimensionamento) e a barra comercial padrão é de
12 m (NBR 7480 fornece barras retas de 12 m; outro valor por parâmetro).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

COMERCIAL = 12.0
_TOL = 1e-9


def _num(v, nome, positivo=True) -> float:
    if not (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)):
        raise ValueError(f"{nome} inválido")
    if (v <= 0) if positivo else (v < 0):
        raise ValueError(f"{nome} deve ser {'positivo' if positivo else 'zero ou positivo'}")
    return float(v)


def quantidade(comprimento: float, espacamento: float) -> int:
    """Barras numa faixa: teto(L/s) + 1, com folga numérica para L múltiplo exato de s."""
    comprimento = _num(comprimento, "comprimento", positivo=False)
    espacamento = _num(espacamento, "espaçamento")
    return math.ceil(comprimento / espacamento - 1e-9) + 1 if comprimento > _TOL else 1


@dataclass(frozen=True)
class Faixa:
    """Faixa de distribuição: segmento de `inicio` a `fim` (m) e espaçamento nominal (m). `quantidade_fixa` (P.6a2,
    D-153): quantidade dada pelo dimensionamento da aplicação (o espaçamento fica o escrito); sem ela, teto(L/s) + 1."""
    inicio: tuple
    fim: tuple
    espacamento: float
    quantidade_fixa: int | None = None

    def __post_init__(self) -> None:
        for p in (self.inicio, self.fim):
            if len(p) != 2:
                raise ValueError("ponto da faixa deve ter x e y")
            for c in p:
                if not (isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c)):
                    raise ValueError("coordenada inválida")
        _num(self.espacamento, "espaçamento")
        q = self.quantidade_fixa
        if q is not None and not (isinstance(q, int) and not isinstance(q, bool) and q >= 1):
            raise ValueError("quantidade fixa da faixa deve ser inteiro positivo")
        if q == 1 and math.dist(self.inicio, self.fim) > _TOL:
            raise ValueError("faixa com comprimento precisa de 2 barras ou mais")
        object.__setattr__(self, "inicio", (float(self.inicio[0]), float(self.inicio[1])))
        object.__setattr__(self, "fim", (float(self.fim[0]), float(self.fim[1])))

    @property
    def comprimento(self) -> float:
        return math.dist(self.inicio, self.fim)

    @property
    def quantidade(self) -> int:
        if self.quantidade_fixa is not None:
            return self.quantidade_fixa
        return quantidade(self.comprimento, self.espacamento)

    @property
    def espacamento_real(self) -> float:
        n = self.quantidade
        return self.comprimento / (n - 1) if n > 1 else 0.0

    def posicoes(self) -> list[tuple[float, float]]:
        n = self.quantidade
        if n == 1:
            return [self.inicio]
        (x0, y0), (x1, y1) = self.inicio, self.fim
        return [(x0 + (x1 - x0) * k / (n - 1), y0 + (y1 - y0) * k / (n - 1)) for k in range(n)]


def texto_faixa(f: Faixa, marca: int, bitola: float) -> str:
    """Texto sobre a faixa no padrão de 4.2: "9 N5 ø 5 C/18" (espaçamento nominal em cm, até uma casa: "C/12.5")."""
    from estructo.desenho.ferros import texto_bitola
    return f"{f.quantidade} N{marca} ø {texto_bitola(bitola)} C/{texto_bitola(f.espacamento * 100)}"


def abscissas_variaveis(trechos) -> list[float]:
    """Abscissas (m, a partir de 0) das barras em trechos seguidos [(comprimento, espaçamento), ...]; a barra da divisa
    entre dois trechos conta uma vez."""
    if not trechos:
        raise ValueError("informe ao menos um trecho")
    xs = [0.0]
    x0 = 0.0
    for comp, esp in trechos:
        comp = _num(comp, "comprimento do trecho")
        n = quantidade(comp, esp)
        xs += [x0 + comp * k / (n - 1) for k in range(1, n)]
        x0 += comp
    return xs


@dataclass(frozen=True)
class Corrido:
    pecas: list
    emenda: float

    @property
    def total(self) -> float:
        return sum(self.pecas)


def corrido(comprimento: float, emenda: float, comercial: float = COMERCIAL) -> Corrido:
    """Ferro corrido de `comprimento` (m) em barras comerciais com emendas de `emenda` (m): peças cheias e a última
    com o que falta mais a emenda."""
    comprimento = _num(comprimento, "comprimento")
    emenda = _num(emenda, "emenda", positivo=False)
    comercial = _num(comercial, "comprimento comercial")
    if comprimento <= comercial + _TOL:
        return Corrido([comprimento], emenda)
    passo = comercial - emenda
    if passo <= _TOL:
        raise ValueError("emenda maior ou igual à barra comercial")
    pecas = [comercial]
    coberto = comercial
    while coberto < comprimento - _TOL:
        resta = comprimento - coberto
        if resta + emenda <= comercial + _TOL:
            pecas.append(resta + emenda)
            break
        pecas.append(comercial)
        coberto += passo
    return Corrido(pecas, emenda)


@dataclass(frozen=True)
class Variavel:
    comprimentos: list

    @property
    def total(self) -> float:
        return sum(self.comprimentos)

    @property
    def medio(self) -> float:
        return self.total / len(self.comprimentos)


def variavel(inicial: float, final: float, n: int) -> Variavel:
    """Ferro variável: n barras com o comprimento variando em linha de `inicial` a `final` (m)."""
    inicial = _num(inicial, "comprimento inicial")
    final = _num(final, "comprimento final")
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError("quantidade deve ser inteiro positivo")
    if n == 1:
        if abs(final - inicial) > _TOL:
            raise ValueError("uma barra só não varia: comprimento inicial e final devem ser iguais")
        return Variavel([inicial])
    return Variavel([inicial + (final - inicial) * k / (n - 1) for k in range(n)])
