"""Dados de vento do edifício (D.2Q, pedido de 07/11/2026). Sem Qt e sem cálculo de forças (G05).

V0 (velocidade básica, m/s) vem do mapa de isopletas da NBR 6123 (estructo.normas.isopletas) ou é informado.
S1 (fator topográfico), S2 (rugosidade: categoria e classe, NBR 6123 item 5.3) e S3 (fator estatístico) são
informados pelo usuário; o S2 em função da altura e as forças entram no G05. Edição: NBR 6123:2023
(DUVIDAS D-15, decidido em 08/11/2026): as categorias I a V e as classes A a C seguem a nomenclatura da norma.

Casos de vento (VEN-02, pedido de 09/11/2026, como a tabela do TQS): cada caso tem o ângulo de incidência, o
coeficiente de arrasto Ca e, opcionalmente, a cota a partir da qual o vento atua. O Ca é dado de entrada, digitado
pelo usuário (NBR 6123, gráficos do coeficiente de arrasto) ou calculado pelas dimensões do edifício
(`estructo.cargas.arrasto`, D-472). Ca vazio = não informado. A excentricidade da força de arrasto (NBR 6123, item da excentricidade das
forças de arrasto) vale para todos os casos.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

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
FAIXA_CPI = (-1.0, 1.0)
FAIXA_CA = (0.5, 2.5)          # faixa de digitação (os gráficos de Ca da NBR 6123 ficam dentro dela)
FAIXA_EXCENTRICIDADE = (0.0, 30.0)   # % da dimensão perpendicular ao vento
EXCENTRICIDADE_PADRAO = 15.0   # % — como o padrão do TQS; a maior das duas da NBR 6123 (hipótese conservadora)
ANGULOS_PADRAO = (90.0, 270.0, 0.0, 180.0)   # graus, na ordem do TQS: +Y, -Y, +X, -X


@dataclass
class CasoVento:
    angulo: float                      # rad, a partir do eixo X do edifício, anti-horário (ADR-0001)
    ca: float | None = None            # coeficiente de arrasto; None = não informado (cálculo no G05)
    cota_inicial: float | None = None  # m; None = começa no Térreo, como o TQS (sem ele, no piso mais baixo; D-3091)


def casos_padrao() -> list[CasoVento]:
    return [CasoVento(math.radians(a)) for a in ANGULOS_PADRAO]


@dataclass
class Vento:
    v0: float = 0.0             # m/s; 0 = não informado
    origem_v0: str = ""         # ex.: "mapa de isopletas: entre 30 e 35 m/s, adotada a maior"
    s1: float = 1.0
    categoria: str = "IV"
    classe: str = "B"
    s3: float = 1.0
    observacao: str = ""
    casos: list[CasoVento] = field(default_factory=casos_padrao)
    excentricidade: float = EXCENTRICIDADE_PADRAO   # %, em todos os casos
    casos_nas_plantas: bool = True                  # mostrar os casos de vento nas plantas de formas
    # D-472: gráfico do Ca (NBR 6123:2023, 6.1.2): "baixa" (Figura 4, padrão e conservador) ou "alta" (Figura 5,
    # só com os requisitos de 6.1.3.1, conferidos pelo usuário)
    turbulencia: str = "baixa"
    # MET.21c2 (D-3078): vento nas terças do edifício metálico e a pressão interna (NBR 6123:2023, 6.3.2); o padrão envolve as faces
    # permeáveis de 6.3.2.1 a) e b)
    cobertura: bool = True
    cpi_max: float = 0.2
    cpi_min: float = -0.3
    paredes: bool = True                            # MET.21e (D-3111): pressão da parede ao longo dos pilares, no metálico

    def __post_init__(self) -> None:
        # arquivo e template guardam os casos como dicionários; campo desconhecido = TypeError (arquivo inválido)
        if isinstance(self.casos, list):
            self.casos = [CasoVento(**c) if isinstance(c, dict) else c for c in self.casos]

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
    if not _numero(v.excentricidade) or not FAIXA_EXCENTRICIDADE[0] <= v.excentricidade <= FAIXA_EXCENTRICIDADE[1]:
        erros.append(("excentricidade", f"excentricidade deve estar entre {FAIXA_EXCENTRICIDADE[0]:g} e "
                                        f"{FAIXA_EXCENTRICIDADE[1]:g} %."))
    if not isinstance(v.casos_nas_plantas, bool):
        erros.append(("casos_nas_plantas", "casos_nas_plantas deve ser verdadeiro ou falso."))
    if v.turbulencia not in ("baixa", "alta"):
        erros.append(("turbulencia", f"turbulência desconhecida ({v.turbulencia})."))
    if not isinstance(v.paredes, bool):
        erros.append(("paredes", "vento nas paredes deve ser verdadeiro ou falso."))
    if not isinstance(v.cobertura, bool):
        erros.append(("cobertura", "vento na cobertura deve ser verdadeiro ou falso."))
    if not all(_numero(c) and FAIXA_CPI[0] <= c <= FAIXA_CPI[1] for c in (v.cpi_max, v.cpi_min)):
        erros.append(("cpi_max", "cpi deve estar entre -1 e 1."))
    elif v.cpi_min > v.cpi_max:
        erros.append(("cpi_min", "o cpi mínimo não pode passar do máximo."))
    erros.extend(validar_casos(v.casos))
    return erros


def validar_casos(casos) -> list[tuple[str, str]]:
    if not isinstance(casos, list) or not all(isinstance(c, CasoVento) for c in casos):
        return [("casos", "casos de vento inválidos.")]
    erros, vistos = [], set()
    for k, c in enumerate(casos, start=1):
        if not _numero(c.angulo) or not 0.0 <= c.angulo < 2 * math.pi:
            erros.append((f"casos[{k - 1}].angulo", f"caso {k}: ângulo deve estar entre 0° e 360° (exclusive)."))
        else:
            graus = round(math.degrees(c.angulo), 6)
            if graus in vistos:
                erros.append((f"casos[{k - 1}].angulo", f"caso {k}: ângulo {graus:g}° repetido."))
            vistos.add(graus)
        if c.ca is not None and (not _numero(c.ca) or not FAIXA_CA[0] <= c.ca <= FAIXA_CA[1]):
            erros.append((f"casos[{k - 1}].ca", f"caso {k}: Ca deve estar entre {FAIXA_CA[0]:g} e {FAIXA_CA[1]:g} "
                                                "(ou vazio = não informado)."))
        if c.cota_inicial is not None and not _numero(c.cota_inicial):
            erros.append((f"casos[{k - 1}].cota_inicial", f"caso {k}: cota inicial deve ser um número."))
    return erros
