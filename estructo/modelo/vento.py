"""Dados de vento do edifício (D.2Q, pedido de 07/11/2026). Sem Qt e sem cálculo de forças (G05).

V0 (velocidade básica, m/s) vem do mapa de isopletas da NBR 6123 (estructo.normas.isopletas) ou é informado.
S1 (fator topográfico), S2 (rugosidade: categoria e classe, NBR 6123 item 5.3) e S3 (fator estatístico) são
informados pelo usuário; o S2 em função da altura e as forças entram no G05. Edição: NBR 6123:2023
(DUVIDAS D-15, decidido em 08/11/2026): as categorias I a V e as classes A a C seguem a nomenclatura da norma.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

CATEGORIAS_RUGOSIDADE = ("I", "II", "III", "IV", "V")
DESCRICAO_CATEGORIA = {        # resumos próprios; a definição de cada categoria está no item 5.3 da NBR 6123
    "I": "mar, lagos e rios largos",
    "II": "campo aberto, quase sem obstáculos",
    "III": "campo com sebes, muros e casas esparsas",
    "IV": "bairros, subúrbios e áreas industriais",
    "V": "centro de cidade grande, prédios altos",
}
CLASSES_EDIFICACAO = ("A", "B", "C")
DESCRICAO_CLASSE = {"A": "maior dimensão até 20 m", "B": "maior dimensão entre 20 m e 50 m",
                    "C": "maior dimensão acima de 50 m"}
FAIXA_V0 = (20.0, 60.0)        # m/s; o mapa vai de 30 a 50 m/s
FAIXA_S = (0.5, 2.0)


@dataclass
class Vento:
    v0: float = 0.0             # m/s; 0 = não informado
    origem_v0: str = ""         # ex.: "mapa de isopletas: entre 30 e 35 m/s, adotada a maior"
    s1: float = 1.0
    categoria: str = "IV"
    classe: str = "B"
    s3: float = 1.0
    observacao: str = ""

    @property
    def informado(self) -> bool:
        return self.v0 > 0


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validar_vento(v: Vento) -> list[tuple[str, str]]:
    erros = []
    if not _numero(v.v0) or (v.v0 != 0 and not FAIXA_V0[0] <= v.v0 <= FAIXA_V0[1]):
        erros.append(("v0", f"V0 deve estar entre {FAIXA_V0[0]:g} e {FAIXA_V0[1]:g} m/s (ou 0 = não informado)."))
    for campo in ("s1", "s3"):
        valor = getattr(v, campo)
        if not _numero(valor) or not FAIXA_S[0] <= valor <= FAIXA_S[1]:
            erros.append((campo, f"{campo.upper()} deve estar entre {FAIXA_S[0]:g} e {FAIXA_S[1]:g}."))
    if v.categoria not in CATEGORIAS_RUGOSIDADE:
        erros.append(("categoria", f"categoria de rugosidade desconhecida ({v.categoria})."))
    if v.classe not in CLASSES_EDIFICACAO:
        erros.append(("classe", f"classe da edificação desconhecida ({v.classe})."))
    for campo in ("origem_v0", "observacao"):
        if not isinstance(getattr(v, campo), str):
            erros.append((campo, f"{campo} deve ser texto."))
    return erros
