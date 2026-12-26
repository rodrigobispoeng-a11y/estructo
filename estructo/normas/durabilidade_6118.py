"""Durabilidade pela NBR 6118, seções 6 e 7 (classe de agressividade e cobrimento). Sem Qt.

Valores numéricos da tabela 7.2 (cobrimento nominal com Δc = 10 mm) e da tabela 7.1
(classe mínima de concreto). Conferido em 07/11/2026 no texto da NBR 6118:2023 com a Emenda 1:2026
(docs/DUVIDAS.md, D-02, D-11 e D-12): as tabelas 7.1 e 7.2 e as notas c e d da 7.2 têm os mesmos
números da 2014 e a Emenda não altera a seção 7. Muda o 7.4.7.4: na 2023 o Δc = 5 mm só vale para
estruturas projetadas pela NBR 9062 (pré-moldados). Unidade: mm.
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
# Tabela 7.2, nota b (pedido de 21/11/2026, D-432): face superior de lajes e vigas revestida (contrapiso, piso
# cerâmico, carpete, madeira, piso de elevado desempenho…) pode seguir o 7.4.7.5, com c_nom ≥ 15 mm
ELEMENTO_FACE_SUPERIOR = "face superior revestida (laje/viga)"
COBRIMENTO_MINIMO_FACE_REVESTIDA = 15.0
ELEMENTOS_EDIFICIO = ELEMENTOS + (ELEMENTO_AGUA, ELEMENTO_FACE_SUPERIOR)
# Tabela 7.2, nota d (2014 e 2023): trecho de pilar em contato com o solo junto à fundação tem
# c_nom ≥ 45 mm. Mantido mesmo com controle rigoroso no perfil 2014 (hipótese conservadora, DUVIDAS D-11);
# no perfil 2023 o Δc = 5 mm não se aplica a estruturas moldadas no local (7.4.7.4).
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
# 7.4.7.4 da NBR 6118:2023: o Δc = 5 mm é só para estruturas projetadas pela NBR 9062. O Estructo ainda
# não trata pré-moldados, então no perfil 2023 a redução não é aplicada (DUVIDAS D-02).
AVISO_CONTROLE_2023 = ("Na NBR 6118:2023 (7.4.7.4) o Δc = 5 mm é previsto para estruturas da NBR 9062 (pré-moldados); "
                       "liberado aqui a critério do projetista (D-432).")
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


def perfil_2014(norma: str) -> bool:
    return norma.startswith("NBR 6118:2014")


def reducao_controle_aplicavel(norma: str) -> bool:
    """O Δc = 5 mm do 7.4.7.4. Até 21/11/2026 só no perfil 2014 (na 2023 o item restringe a redução às estruturas da
    NBR 9062, D-02); decisão do Eng. Rodrigo em 21/11/2026 (D-432): liberado também no perfil 2023, a critério do
    engenheiro, que marca a caixa sob a responsabilidade dele."""
    return True


# Tabela 6.1, notas a e b (D-432): uma classe mais branda (uma classe acima na tabela). Nota a: microclima de
# ambientes internos secos (salas, dormitórios, banheiros, cozinhas e áreas de serviço de apartamentos residenciais e
# conjuntos comerciais) ou concreto revestido com argamassa e pintura; vale para urbano (II), marinho e industrial
# (III) e industrial (IV). Nota b: clima seco (umidade relativa média ≤ 65 %), partes protegidas de chuva em ambiente
# predominantemente seco ou regiões onde raramente chove; vale para urbano (II) e industrial (III). Hipótese
# conservadora D-432: as duas notas não somam (no máximo uma classe) e a nota b não vale na CAA IV (na tabela, a IV
# não tem a nota b).
NOTA_A = ("Tabela 6.1, nota a: ambiente interno seco ou concreto revestido com argamassa e pintura "
          "(uma classe mais branda)")
NOTA_B = ("Tabela 6.1, nota b: clima seco (UR média ≤ 65 %) ou parte protegida de chuva em ambiente seco "
          "(uma classe mais branda)")


def caa_de_projeto(caa: str, nota_a: bool = False, nota_b: bool = False) -> str:
    """A classe usada no projeto (cobrimentos, classe mínima do concreto, abertura de fissuras) com as notas a e b
    da tabela 6.1: uma classe mais branda, no máximo uma, nunca abaixo da I."""
    i = _indice(caa)
    if i == 0:
        return caa
    if nota_a or (nota_b and caa in ("II", "III")):
        return CLASSES_AGRESSIVIDADE[i - 1]
    return caa


def _origem(norma: str, item: str) -> str:
    return f"NBR 6118:{'2014' if perfil_2014(norma) else '2023'} {item}"


def cobrimento_nominal(caa: str, elemento: str, norma: str, protendido: bool = False,
                       controle_rigoroso: bool = False) -> Cobrimento:
    tabela = _COBRIMENTO_CP if protendido else _COBRIMENTO_CA
    if elemento == ELEMENTO_AGUA:
        # Tabela 7.2, nota c (2014 e 2023): reservatórios e superfícies expostas a ambientes agressivos
        # seguem os cobrimentos da CAA IV. Um só valor para todos os elementos em contato com a água:
        # linha viga/pilar (laje poderia usar a linha laje, 5 mm menor; conservador, DUVIDAS D-12).
        base = cobrimento_nominal("IV", "viga/pilar", norma, protendido, controle_rigoroso)
        return Cobrimento(elemento, base.valor, _origem(norma, "tabela 7.2, nota c (CAA IV), linha viga/pilar "
                                                               "(DUVIDAS D-12)"))
    if elemento == ELEMENTO_FACE_SUPERIOR:
        # 7.4.7.5: c_nom ≥ φ da barra, ≥ φ do feixe e ≥ 0,5 φ da bainha; a tabela 7.2 nota b fixa o piso de 15 mm.
        # O Δc não se aplica (o 15 mm já é o nominal mínimo); a conferência com o φ fica no detalhamento (D-432)
        return Cobrimento(elemento, COBRIMENTO_MINIMO_FACE_REVESTIDA,
                          _origem(norma, "tabela 7.2, nota b e 7.4.7.5 (≥ 15 mm e ≥ φ da barra)"))
    if elemento == "pilar junto à fundação":
        base = cobrimento_nominal(caa, "viga/pilar", norma, protendido, controle_rigoroso)
        valor = max(base.valor, COBRIMENTO_MINIMO_PILAR_FUNDACAO)
        return Cobrimento(elemento, valor, _origem(norma, "tabela 7.2, nota d (mínimo 45 mm junto à fundação, "
                                                          "DUVIDAS D-11)"))
    if elemento not in tabela:
        raise ValueError(f"elemento desconhecido: {elemento}")
    valor = float(tabela[elemento][_indice(caa)])
    item = "tabela 7.2"
    if protendido and elemento == "em contato com o solo":
        item = "tabela 7.2, hipótese conservadora para protendido"
    if controle_rigoroso and reducao_controle_aplicavel(norma):
        valor -= REDUCAO_CONTROLE_RIGOROSO
        item = ("tabela 7.2 e 7.4.7.4 (Δc = 5 mm)" if perfil_2014(norma)
                else "tabela 7.2 e 7.4.7.4 (Δc = 5 mm, liberado por decisão do projetista, D-432)")
    elif controle_rigoroso:
        item = "tabela 7.2; 7.4.7.4 não reduz (só NBR 9062)"
    return Cobrimento(elemento, valor, _origem(norma, item))


def classe_minima(caa: str, protendido: bool = False) -> float:
    """fck mínimo (MPa) da tabela 7.1."""
    return float((_CLASSE_MINIMA_CP if protendido else _CLASSE_MINIMA_CA)[_indice(caa)])


# NBR 14432 (TRRF) e NBR 15200 (projeto em situação de incêndio)
TRRF_PADRAO = (30, 60, 90, 120, 180)   # minutos
VERIFICAR_INCENDIO, NAO_VERIFICAR_INCENDIO = "Verificar (NBR 15200)", "Não verificar (declarar no memorial)"
METODOS_INCENDIO = (VERIFICAR_INCENDIO, NAO_VERIFICAR_INCENDIO)
