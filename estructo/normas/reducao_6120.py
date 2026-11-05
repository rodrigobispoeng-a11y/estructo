"""Redução das cargas variáveis em pilares e fundações pelo número de pisos (C.13.1). Sem Qt.

Situação normativa (DUVIDAS D-12): a edição vigente é a NBR 6120:2019 ("Ações para o cálculo de
estruturas de edificações"). O agente não tem o texto da 2019. Fontes secundárias indicam que a
2019 traz um multiplicador αn das cargas variáveis numa tabela própria (citada como "tabela 19";
numeração e item a conferir), com valores iguais aos da NBR 6120:1980 2.2.1.8 e com exclusões
(garagens, coberturas, reservatórios, depósitos, áreas de reunião, entre outras) e a regra de
contar só conjuntos de pisos adjacentes de mesmo uso. Nada disso foi conferido no texto.

Por isso (HIPÓTESE CONSERVADORA, D-12):
- a redução vem DESATIVADA em todo edifício (0 %);
- a tabela da NBR 6120:1980 2.2.1.8 existe só como MODELO PARA CONFERÊNCIA (`tabela_modelo_1980`),
  que o usuário carrega e confere de propósito; nunca é aplicada automaticamente;
- a tabela usada no cálculo é a do edifício, editável, cada linha com a sua origem.

Convenção da tabela (lida como a da 1980): cada linha (n, r) vale para n pisos ou mais, até a
linha seguinte; a última linha vale para "n ou mais". Abaixo da primeira linha a redução é 0 %.
Percentuais em % (0 a 100) da soma das cargas variáveis dos pisos considerados; o multiplicador
aplicado à carga é α = 1 − r/100 (o αn das fontes secundárias da 2019).
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Any

EDICAO_VIGENTE = "NBR 6120:2019"
D12 = "DUVIDAS D-12"
ORIGEM_MODELO_1980 = "NBR 6120:1980 2.2.1.8 — conferir na NBR 6120:2019 (DUVIDAS D-12)"
ORIGEM_DESATIVADA = "redução desativada: 0 % (padrão conservador, DUVIDAS D-12)"
PERCENTUAL_MINIMO, PERCENTUAL_MAXIMO = 0.0, 100.0

# NBR 6120:1980 2.2.1.8 (pisos que atuam sobre o elemento → redução da carga acidental, %):
# 1, 2 e 3 → 0; 4 → 20; 5 → 40; 6 ou mais → 60. Transcrição do pedido do Eng. Rodrigo; conferir.
_MODELO_1980: tuple[tuple[int, float], ...] = ((1, 0.0), (4, 20.0), (5, 40.0), (6, 60.0))


class ReducaoInvalida(ValueError):
    """Tabela de redução que não permite obter o percentual (ver `percentual_por_pisos`)."""


@dataclass(frozen=True)
class LinhaModelo:
    pisos: int           # a partir de quantos pisos a linha vale
    percentual: float    # %, 0 a 100
    origem: str


def tabela_modelo_1980() -> list[LinhaModelo]:
    """Modelo para conferência (NBR 6120:1980 2.2.1.8). Nunca aplicado sem ação do usuário."""
    return [LinhaModelo(n, r, ORIGEM_MODELO_1980) for n, r in _MODELO_1980]


def _inteiro(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _numero(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and isfinite(x)


def percentual_por_pisos(tabela: list[tuple[int, float]], n: int) -> tuple[float, int | None]:
    """Percentual de redução (%) para `n` pisos e a linha usada (pisos da linha; None = nenhuma).

    `tabela`: pares (pisos ≥ 1 inteiro, percentual 0..100), em qualquer ordem, sem pisos repetidos.
    Vale a linha de maior `pisos` ≤ n; n abaixo da primeira linha (ou n = 0) dá 0 % e None."""
    if not _inteiro(n) or n < 0:
        raise ReducaoInvalida(f"número de pisos inválido: {n!r}")
    vistos = set()
    for pisos, percentual in tabela:
        if not _inteiro(pisos) or pisos < 1:
            raise ReducaoInvalida(f"número de pisos da tabela deve ser inteiro ≥ 1: {pisos!r}")
        if not _numero(percentual) or not PERCENTUAL_MINIMO <= percentual <= PERCENTUAL_MAXIMO:
            raise ReducaoInvalida(f"percentual fora de 0 a 100 %: {percentual!r}")
        if pisos in vistos:
            raise ReducaoInvalida(f"linha repetida para {pisos} pisos")
        vistos.add(pisos)
    aplicaveis = [(p, r) for p, r in tabela if p <= n]
    if not aplicaveis:
        return 0.0, None
    pisos, percentual = max(aplicaveis)
    return float(percentual), pisos


def multiplicador(percentual: float) -> float:
    """α = 1 − r/100, multiplicador da soma das cargas variáveis dos pisos considerados."""
    if not _numero(percentual) or not PERCENTUAL_MINIMO <= percentual <= PERCENTUAL_MAXIMO:
        raise ReducaoInvalida(f"percentual fora de 0 a 100 %: {percentual!r}")
    return 1.0 - percentual / 100.0
