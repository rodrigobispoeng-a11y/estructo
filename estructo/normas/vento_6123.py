"""Velocidade característica e pressão dinâmica do vento pela NBR 6123:1988 (C.12.1). Sem Qt.

Edição: NBR 6123:1988 (texto conhecido pelo agente). Existe uma edição 2023 da NBR 6123 (com
errata incorporada em 2025) que o agente não tem; até a conferência, toda origem gerada aqui
leva a marca "(edição 2023 a conferir, DUVIDAS D-10)". Os números das tabelas 1 e 3 foram
transcritos de memória técnica e precisam de conferência humana (DUVIDAS D-10), como na D-02.

Fórmulas (citadas pelo item; texto da norma não reproduzido):
- 4.2: Vk = V0 · S1 · S2 · S3 (m/s) e q = 0,613 · Vk² (N/m², Vk em m/s).
- 5.2: fator topográfico S1 (terreno plano ou fracamente acidentado 1,0; vale profundo protegido
  0,9; talude ou morro: fórmula da 5.2 b, NÃO implementada, o usuário informa S1 com origem).
- 5.3.3 e tabela 1: S2 = b · Fr · (z/10)^p, válido até a altura gradiente zg da categoria; Fr é
  sempre o da categoria II para a classe (5.3.3).
- 5.3.1: categorias de rugosidade I a V; 5.3.2: classes A, B, C pela maior dimensão.
- 5.4 e tabela 3: fator estatístico S3 por grupo 1 a 5.
- Seção 4 (força de arrasto): Fa = Ca · q · Ae (subitem exato a conferir, DUVIDAS D-10).

Unidades (ADR-0001): velocidade em m/s (não há grandeza de velocidade no ADR; m/s é a unidade
da própria norma); pressão interna em kPa (= kN/m²): a conversão N/m² → kPa (÷ 1000) é feita
aqui, na saída de `pressao_dinamica`, e tem teste dimensional; força em kN; comprimento em m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

NORMA = "NBR 6123:1988"
NOTA_EDICAO = "(edição 2023 a conferir, DUVIDAS D-10)"


def origem(item: str) -> str:
    """Texto de origem de um valor calculado aqui, ex.: 'NBR 6123:1988 5.3.3, tabela 1 (...)'."""
    return f"{NORMA} {item} {NOTA_EDICAO}"


# --- 4.2: pressão dinâmica -----------------------------------------------------------------
COEF_PRESSAO_DINAMICA = 0.613   # N·s²/m⁴ (4.2: q [N/m²] = 0,613 · Vk² [m/s]); ≈ ρ_ar/2
PA_POR_KPA = 1000.0             # 1 kPa = 1000 N/m² (conversão para a unidade interna, ADR-0001)

# --- 5.2: fator topográfico S1 -------------------------------------------------------------
CASO_S1_PLANO = "plano"                   # 5.2 a): terreno plano ou fracamente acidentado
CASO_S1_VALE = "vale"                     # 5.2 c): vale profundo protegido de ventos de qualquer direção
CASO_S1_USUARIO = "talude ou morro"       # 5.2 b): fórmula não implementada; S1 informado pelo usuário
CASOS_S1 = (CASO_S1_PLANO, CASO_S1_VALE, CASO_S1_USUARIO)
S1_NORMATIVO = {CASO_S1_PLANO: 1.0, CASO_S1_VALE: 0.9}
ITEM_S1 = {CASO_S1_PLANO: "5.2 a)", CASO_S1_VALE: "5.2 c)", CASO_S1_USUARIO: "5.2 b)"}
DESCRICAO_CASO_S1 = {   # resumo em palavras próprias
    CASO_S1_PLANO: "Terreno plano ou pouco acidentado: S1 = 1,0 (5.2 a).",
    CASO_S1_VALE: "Vale profundo, protegido do vento em todas as direções: S1 = 0,9 (5.2 c).",
    CASO_S1_USUARIO: ("Talude ou morro: S1 varia com a altura e a inclinação (5.2 b); o Estructo "
                      "ainda não calcula este caso, informe S1 e a origem do valor."),
}
S1_MINIMO_NORMATIVO = 0.9   # menor valor previsto na 5.2 (vale protegido); abaixo disso: aviso

# --- 5.3: fator S2 -------------------------------------------------------------------------
CATEGORIAS = ("I", "II", "III", "IV", "V")
CLASSES = ("A", "B", "C")
DESCRICAO_CATEGORIA = {   # 5.3.1, resumo em palavras próprias
    "I": "Superfícies lisas e extensas: mar calmo, lagos e rios largos, pântanos sem vegetação.",
    "II": "Terreno aberto e quase plano, com poucos obstáculos isolados e baixos (cota média até cerca de 1 m).",
    "III": "Terreno plano ou ondulado com obstáculos esparsos: sebes, muros, casas de campo (cota média cerca de 3 m).",
    "IV": "Muitos obstáculos pouco espaçados: zonas florestais, industriais ou urbanizadas (cota média cerca de 10 m).",
    "V": "Obstáculos grandes, altos e pouco espaçados: centros de grandes cidades (cota média 25 m ou mais).",
}
DESCRICAO_CLASSE = {      # 5.3.2, resumo em palavras próprias
    "A": "Maior dimensão horizontal ou vertical da superfície frontal até 20 m.",
    "B": "Maior dimensão horizontal ou vertical da superfície frontal entre 20 m e 50 m.",
    "C": "Maior dimensão horizontal ou vertical da superfície frontal acima de 50 m.",
}
# HIPÓTESE CONSERVADORA (DUVIDAS D-11): abaixo de 5 m acima do terreno o S2 é o de z = 5 m (a
# tabela 2 começa em "até 5 m"); como S2 cresce com z, isso nunca reduz o valor.
Z_MINIMO_S2 = 5.0   # m


@dataclass(frozen=True)
class ParametrosS2:
    """Linha da tabela 1 (5.3.3) para uma categoria e uma classe."""
    b: float
    p: float
    fr: float     # fator de rajada; sempre o da categoria II da mesma classe (5.3.3)
    zg: float     # m, altura gradiente: limite de validade da expressão de S2


# Tabela 1 (NBR 6123:1988), transcrição a conferir (DUVIDAS D-10).
# Altura gradiente zg (m) por categoria.
_ZG = {"I": 250.0, "II": 300.0, "III": 350.0, "IV": 420.0, "V": 500.0}
# Fator de rajada Fr da categoria II, por classe.
_FR = {"A": 1.00, "B": 0.98, "C": 0.95}
# (b, p) por categoria, classes A, B, C.
_B_P = {
    "I": ((1.10, 0.06), (1.11, 0.065), (1.12, 0.07)),
    "II": ((1.00, 0.085), (1.00, 0.09), (1.00, 0.10)),
    "III": ((0.94, 0.10), (0.94, 0.105), (0.93, 0.115)),
    "IV": ((0.86, 0.12), (0.85, 0.125), (0.84, 0.135)),
    "V": ((0.74, 0.15), (0.73, 0.16), (0.71, 0.175)),
}
TABELA_1: dict[tuple[str, str], ParametrosS2] = {
    (cat, cls): ParametrosS2(b, p, _FR[cls], _ZG[cat])
    for cat, linhas in _B_P.items() for cls, (b, p) in zip(CLASSES, linhas)
}

# --- 5.4: fator estatístico S3 (tabela 3; transcrição a conferir, DUVIDAS D-10) -------------
GRUPOS_S3 = (1, 2, 3, 4, 5)
S3_POR_GRUPO = {1: 1.10, 2: 1.00, 3: 0.95, 4: 0.88, 5: 0.83}
DESCRICAO_GRUPO_S3 = {   # resumo em palavras próprias
    1: "Edificações essenciais após uma tempestade ou cuja ruína ameaça muitas pessoas: hospitais, "
       "quartéis de bombeiros e de forças de segurança, centrais de comunicação.",
    2: "Edificações com alto fator de ocupação: residências, hotéis, comércio, indústria.",
    3: "Edificações com baixo fator de ocupação: depósitos, silos, construções rurais.",
    4: "Vedações: telhas, vidros, painéis de fechamento.",
    5: "Edificações temporárias e estruturas dos grupos 1 a 3 durante a construção.",
}

# Faixa das isopletas da velocidade básica (figura 1 da 1988): fora dela, aviso (não erro).
V0_MINIMO_ISOPLETAS, V0_MAXIMO_ISOPLETAS = 30.0, 50.0   # m/s


class VentoInvalido(ValueError):
    """Dado de entrada fora do domínio das fórmulas da NBR 6123."""


def _numero(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def parametros_s2(categoria: str, classe: str) -> ParametrosS2:
    """Tabela 1 (5.3.3). Categoria I..V e classe A, B, C."""
    try:
        return TABELA_1[(categoria, classe)]
    except (KeyError, TypeError):
        raise VentoInvalido(f"categoria {categoria!r} ou classe {classe!r} inválida "
                            f"(use {', '.join(CATEGORIAS)} e {', '.join(CLASSES)}; 5.3.1 e 5.3.2).") from None


def classe_por_dimensao(maior_dimensao: float) -> str:
    """Classe pela maior dimensão horizontal ou vertical da superfície frontal, em m (5.3.2):
    A até 20 m, B acima de 20 m até 50 m, C acima de 50 m."""
    if not _numero(maior_dimensao) or maior_dimensao <= 0:
        raise VentoInvalido(f"maior dimensão inválida: {maior_dimensao!r} (m, maior que zero).")
    if maior_dimensao <= 20.0:
        return "A"
    if maior_dimensao <= 50.0:
        return "B"
    return "C"


def fator_s1(caso: str, s1_usuario: float | None = None) -> float:
    """S1 (5.2). Plano 1,0 (5.2 a); vale protegido 0,9 (5.2 c); talude ou morro: o valor
    informado pelo usuário (a fórmula da 5.2 b não está implementada)."""
    if caso in S1_NORMATIVO:
        return S1_NORMATIVO[caso]
    if caso == CASO_S1_USUARIO:
        if not _numero(s1_usuario) or s1_usuario <= 0:
            raise VentoInvalido("talude ou morro: informe S1 (maior que zero) e a origem do valor (5.2 b).")
        return float(s1_usuario)
    raise VentoInvalido(f"caso de S1 desconhecido: {caso!r} (use {', '.join(CASOS_S1)}).")


def fator_s2(z: float, categoria: str, classe: str) -> float:
    """S2 = b · Fr · (z/10)^p (5.3.3, tabela 1), z em m acima do terreno.

    z < 5 m usa z = 5 m (HIPÓTESE CONSERVADORA, DUVIDAS D-11). z acima da altura gradiente zg
    da categoria está fora da validade da expressão: erro (não se extrapola)."""
    par = parametros_s2(categoria, classe)
    if not _numero(z) or z < 0:
        raise VentoInvalido(f"altura acima do terreno inválida: {z!r} (m, z ≥ 0).")
    if z > par.zg:
        raise VentoInvalido(f"z = {z:.2f} m acima da altura gradiente da categoria {categoria} "
                            f"(zg = {par.zg:.0f} m, 5.3.3): expressão de S2 fora da validade.")
    z_calc = max(z, Z_MINIMO_S2)
    return par.b * par.fr * (z_calc / 10.0) ** par.p


def fator_s3(grupo: int) -> float:
    """S3 por grupo 1 a 5 (5.4, tabela 3)."""
    if isinstance(grupo, bool) or grupo not in S3_POR_GRUPO:
        raise VentoInvalido(f"grupo de S3 inválido: {grupo!r} (use 1 a 5; tabela 3).")
    return S3_POR_GRUPO[grupo]


def velocidade_caracteristica(v0: float, s1: float, s2: float, s3: float) -> float:
    """Vk = V0 · S1 · S2 · S3 (4.2), m/s."""
    for nome, valor in (("V0", v0), ("S1", s1), ("S2", s2), ("S3", s3)):
        if not _numero(valor) or valor <= 0:
            raise VentoInvalido(f"{nome} inválido: {valor!r} (maior que zero).")
    return v0 * s1 * s2 * s3


def pressao_dinamica(vk: float) -> float:
    """q = 0,613 · Vk² (4.2), com Vk em m/s dá N/m²; devolvido em kPa (unidade interna, ADR-0001)."""
    if not _numero(vk) or vk < 0:
        raise VentoInvalido(f"Vk inválido: {vk!r} (m/s, ≥ 0).")
    return COEF_PRESSAO_DINAMICA * vk ** 2 / PA_POR_KPA


def forca_arrasto(ca: float, q: float, area_efetiva: float) -> float:
    """Fa = Ca · q · Ae (seção 4 da NBR 6123:1988; subitem a conferir, DUVIDAS D-10).
    q em kPa e Ae em m² dão Fa em kN."""
    for nome, valor in (("Ca", ca), ("q", q), ("Ae", area_efetiva)):
        if not _numero(valor) or valor < 0:
            raise VentoInvalido(f"{nome} inválido: {valor!r} (≥ 0).")
    return ca * q * area_efetiva
