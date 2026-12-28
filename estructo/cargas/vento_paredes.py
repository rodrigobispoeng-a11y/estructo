"""Coeficientes de forma externos do vento nas paredes de edificação de planta retangular (MET.21e, D-3111). Sem Qt.

NBR 6123:2023, Tabela 6. `a` e `b` são o maior e o menor lado da planta e `h` a altura. `ao_longo`: vento na direção do lado `a`. Entre a/b = 3/2 e
2, interpolação linear (nota 2); acima de 4, a linha de 2 a 4."""
from __future__ import annotations

from estructo.cargas.vento_cobertura import ForaDaTabela, NAS_PONTAS_LONGAS

# vento ao longo de a: (A1 e B1, A2 e B2, C, D); vento perpendicular a a: (A, B, C1 e D1, C2 e D2); cpe médio
_BAIXO = ((-0.8, -0.5, 0.7, -0.4, 0.7, -0.4, -0.8, -0.4, -0.9), (-0.8, -0.4, 0.7, -0.3, 0.7, -0.5, -0.9, -0.5, -1.0))
_MEDIO = ((-0.9, -0.5, 0.7, -0.5, 0.7, -0.5, -0.9, -0.5, -1.1), (-0.9, -0.4, 0.7, -0.3, 0.7, -0.6, -0.9, -0.5, -1.1))
_ALTO = ((-1.0, -0.6, 0.8, -0.6, 0.8, -0.6, -1.0, -0.6, -1.2), (-1.0, -0.5, 0.8, -0.3, 0.8, -0.6, -1.0, -0.6, -1.2))
TABELA_6 = ((0.5, _BAIXO), (1.5, _MEDIO), (6.0, _ALTO))             # h/b até → linhas de a/b até 3/2 e de 2 a 4


def _linha(a: float, b: float, h: float) -> tuple[float, ...]:
    linhas = next((t for ate, t in TABELA_6 if h / b <= ate), None)
    if linhas is None:
        raise ForaDaTabela("altura acima de seis vezes o menor lado")
    k = min(max((a / b - 1.5) / 0.5, 0.0), 1.0)
    return tuple(x + k * (y - x) for x, y in zip(*linhas))


def frontais(ao_longo: bool, a: float, b: float, h: float) -> tuple[float, float]:
    """Ce das paredes de barlavento e de sotavento."""
    v = _linha(a, b, h)
    return (v[2], v[3]) if ao_longo else (v[4], v[5])


def laterais(ao_longo: bool, a: float, b: float, h: float) -> tuple[tuple[float, float], ...]:
    """((distância da aresta de barlavento até onde vale, Ce), …) das duas paredes paralelas ao vento."""
    v = _linha(a, b, h)
    if not ao_longo:
        return (min(b / 2, 2 * h), v[6]), (float("inf"), v[7])
    primeira = min(max(b / 3, a / 4), 2 * h)
    k = min(max(a / b - 1.0, 0.0), 1.0)                             # nota 3: partes A3 e B3
    return (primeira, v[0]), (max(a / 2, primeira), v[1]), (float("inf"), v[1] + k * (NAS_PONTAS_LONGAS - v[1]))


def cpe_medio(a: float, b: float, h: float) -> tuple[float, float]:
    """(cpe médio, largura da faixa em m) junto à aresta de barlavento das paredes laterais (nota 4), só para fechamentos e fixações."""
    return _linha(a, b, h)[8], min(0.2 * b, h)
