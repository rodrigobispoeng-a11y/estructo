"""Durabilidade pela NBR 6118:2014, seção 6 e 7 (classe de agressividade e cobrimento). Sem Qt.

Valores numéricos da tabela 7.2 (cobrimento nominal com Δc = 10 mm) e da tabela 7.1
(classe mínima de concreto). No perfil NBR 6118:2023 + Emenda 2026 os mesmos valores são usados até a
conferência (docs/DUVIDAS.md, D-02). Unidade: mm.
"""
from __future__ import annotations

from dataclasses import dataclass

CLASSES_AGRESSIVIDADE = ("I", "II", "III", "IV")
DESCRICAO_CAA = {  # tabela 6.1: agressividade e risco de deterioração (resumo próprio)
    "I": "fraca (rural, submersa)",
    "II": "moderada (urbana)",
    "III": "forte (marinha, industrial)",
    "IV": "muito forte (industrial química, respingos de maré)",
}
ELEMENTOS = ("laje", "viga/pilar", "em contato com o solo", "pilar junto à fundação")
# Cobrimentos por edifício (07/11/2026): acrescenta os elementos em contato com a água.
ELEMENTO_AGUA = "em contato com a água"
ELEMENTOS_EDIFICIO = ELEMENTOS + (ELEMENTO_AGUA,)
# Nota da tabela 7.2: trecho de pilar em contato com o solo junto à fundação tem c_nom ≥ 45 mm.
# Mantido mesmo com controle rigoroso (hipótese conservadora, DUVIDAS D-11).
COBRIMENTO_MINIMO_PILAR_FUNDACAO = 45.0

# Tabela 7.2: cobrimento nominal (mm) para Δc = 10 mm
_COBRIMENTO_CA = {
    "laje": (20, 25, 35, 45),
    "viga/pilar": (25, 30, 40, 50),
    "em contato com o solo": (30, 30, 40, 50),
}
_COBRIMENTO_CP = {
    "laje": (25, 30, 40, 50),
    "viga/pilar": (30, 35, 45, 55),
    # HIPÓTESE (DUVIDAS D-02): a tabela 7.2 traz a linha "em contato com o solo" para concreto
    # armado; para protendido usa-se o maior entre essa linha e viga/pilar protendido.
    "em contato com o solo": (30, 35, 45, 55),
}
REDUCAO_CONTROLE_RIGOROSO = 5   # mm, 7.4.7.4: Δc = 5 mm com controle de qualidade rigoroso
# Tabela 7.1: classe mínima de concreto (fck, MPa)
_CLASSE_MINIMA_CA = (20, 25, 30, 40)
_CLASSE_MINIMA_CP = (25, 30, 35, 40)


@dataclass(frozen=True)
class Cobrimento:
    elemento: str
    valor: float      # mm
    origem: str


def _indice(caa: str) -> int:
    try:
        return CLASSES_AGRESSIVIDADE.index(caa)
    except ValueError:
        raise ValueError(f"classe de agressividade desconhecida: {caa}") from None


def _origem(norma: str, item: str) -> str:
    if norma.startswith("NBR 6118:2014"):
        return f"NBR 6118:2014 {item}"
    return f"NBR 6118:2014 {item} (perfil {norma}: a conferir, DUVIDAS D-02)"


def cobrimento_nominal(caa: str, elemento: str, norma: str, protendido: bool = False,
                       controle_rigoroso: bool = False) -> Cobrimento:
    tabela = _COBRIMENTO_CP if protendido else _COBRIMENTO_CA
    if elemento == ELEMENTO_AGUA:
        # HIPÓTESE CONSERVADORA (DUVIDAS D-12): tabela 7.2, nota sobre reservatórios e superfícies
        # expostas à água: usa-se a linha viga/pilar na CAA IV (ou a do edifício, se pior).
        base = cobrimento_nominal("IV", "viga/pilar", norma, protendido, controle_rigoroso)
        return Cobrimento(elemento, base.valor, _origem(norma, "tabela 7.2, CAA IV para superfícies em contato com "
                                                               "água (hipótese conservadora, DUVIDAS D-12)"))
    if elemento == "pilar junto à fundação":
        base = cobrimento_nominal(caa, "viga/pilar", norma, protendido, controle_rigoroso)
        valor = max(base.valor, COBRIMENTO_MINIMO_PILAR_FUNDACAO)
        return Cobrimento(elemento, valor, _origem(norma, "tabela 7.2 e nota (mínimo 45 mm junto à fundação, "
                                                          "DUVIDAS D-11)"))
    if elemento not in tabela:
        raise ValueError(f"elemento desconhecido: {elemento}")
    valor = float(tabela[elemento][_indice(caa)])
    item = "tabela 7.2"
    if protendido and elemento == "em contato com o solo":
        item = "tabela 7.2, hipótese conservadora para protendido"
    if controle_rigoroso:
        valor -= REDUCAO_CONTROLE_RIGOROSO
        item = "tabela 7.2 e 7.4.7.4 (Δc = 5 mm)"
    return Cobrimento(elemento, valor, _origem(norma, item))


def classe_minima(caa: str, protendido: bool = False) -> float:
    """fck mínimo (MPa) da tabela 7.1."""
    return float((_CLASSE_MINIMA_CP if protendido else _CLASSE_MINIMA_CA)[_indice(caa)])


# NBR 14432 (TRRF) e NBR 15200 (projeto em situação de incêndio)
TRRF_PADRAO = (30, 60, 90, 120, 180)   # minutos
METODOS_INCENDIO = ("Tabular (NBR 15200) — verificação ainda não implementada",
                    "Não verificar (declarar no memorial)")
