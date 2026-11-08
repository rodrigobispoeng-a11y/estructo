"""Critérios da distribuição automática de pranchas (D.2O.3, pedido DOC-05 de 07/11/2026). Sem Qt.

Só os dados e a validação: o algoritmo que distribui os detalhes nas folhas vem no G11A (G.6). Os valores
do selo são o padrão provisório do escritório (08/11/2026); margens e espaçamentos ainda são hipótese (DUVIDAS D-14). Dimensões em mm de papel,
a única grandeza do Estructo que não segue o ADR-0001, porque é medida da folha e não da estrutura.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, fields

from estructo.modelo.emissao import FORMATOS_FOLHA

ORDENACOES = ("Manter a sequência numérica", "Otimizar a área útil")
TIPOS_RELACAO = ("Completa (posição, bitola, quantidade, comprimentos)", "Resumida (posição, bitola, quantidade)")
APRESENTACOES_RESUMO = ("Por bitola", "Por bitola e tipo de aço")

# campo: (mínimo, máximo) dos valores numéricos, em mm ou %
FAIXAS = {
    "largura_selo": (50.0, 300.0), "altura_selo": (20.0, 300.0), "largura_campo_pecas": (0.0, 300.0),
    "margem_esquerda": (0.0, 50.0), "margem_demais": (0.0, 50.0),
    "espacamento_horizontal": (0.0, 200.0), "espacamento_vertical": (0.0, 200.0),
    "acrescimo_peso": (0.0, 50.0), "acrescimo_peso_protensao": (0.0, 50.0),
}


@dataclass
class CriteriosPranchas:
    # folha e selo
    formato: str = "A1"
    # selo (carimbo): 180 × 120 mm e campo "Peças detalhadas" de 160 mm, padrão provisório do Eng. Rodrigo em
    # 08/11/2026 (DUVIDAS D-14), tirado dos critérios de plotagem do TQS do escritório; o modelo de folha e
    # carimbo do escritório substitui estes valores quando chegar
    largura_selo: float = 180.0           # mm
    altura_selo: float = 120.0            # mm
    largura_campo_pecas: float = 160.0    # mm, campo "Peças detalhadas" do carimbo
    margem_esquerda: float = 25.0         # mm, lado da encadernação
    margem_demais: float = 10.0           # mm, direita, superior e inferior
    espacamento_horizontal: float = 20.0  # mm entre detalhes
    espacamento_vertical: float = 20.0    # mm entre detalhes
    # caderno: folha menor, com redução de escala opcional
    caderno: bool = False
    formato_caderno: str = "A3"
    permitir_reducao_escala: bool = False
    ordenacao: str = ORDENACOES[0]
    # relação do aço
    tipo_relacao: str = TIPOS_RELACAO[0]
    numero_inicial: int = 1               # primeira posição (N1)
    indicar_comprimento_total: bool = True
    relacao_por_elemento: bool = False
    relacao_por_prancha: bool = True
    # resumo do aço
    apresentacao_resumo: str = APRESENTACOES_RESUMO[0]
    acrescimo_peso: float = 7.5           # % sobre o peso do aço passivo (perdas), DUVIDAS D-06 (08/11/2026)
    so_resumo: bool = False
    comprimento_unitario: bool = False
    representar_curvatura: bool = True
    acrescimo_peso_protensao: float = 0.0  # % sobre o peso do aço de protensão


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validar_criterios_pranchas(c: CriteriosPranchas) -> list[tuple[str, str]]:
    """Lista de (campo, mensagem)."""
    erros = []
    for campo, (minimo, maximo) in FAIXAS.items():
        v = getattr(c, campo)
        if not _numero(v) or not minimo <= v <= maximo:
            erros.append((campo, f"{campo.replace('_', ' ')} deve estar entre {minimo:g} e {maximo:g}."))
    for campo, lista in (("formato", FORMATOS_FOLHA), ("formato_caderno", FORMATOS_FOLHA),
                         ("ordenacao", ORDENACOES), ("tipo_relacao", TIPOS_RELACAO),
                         ("apresentacao_resumo", APRESENTACOES_RESUMO)):
        if getattr(c, campo) not in lista:
            erros.append((campo, f"{campo.replace('_', ' ')} desconhecido ({getattr(c, campo)})."))
    if not isinstance(c.numero_inicial, int) or isinstance(c.numero_inicial, bool) or c.numero_inicial < 1:
        erros.append(("numero_inicial", "número inicial da relação deve ser inteiro ≥ 1."))
    for f in fields(c):
        if f.type in ("bool", bool) and not isinstance(getattr(c, f.name), bool):
            erros.append((f.name, f"{f.name.replace('_', ' ')} deve ser sim ou não."))
    if not erros and c.largura_campo_pecas > c.largura_selo:
        erros.append(("largura_campo_pecas", "o campo \"Peças detalhadas\" não cabe na largura do selo."))
    if not erros and c.caderno and FORMATOS_FOLHA.index(c.formato_caderno) <= FORMATOS_FOLHA.index(c.formato):
        erros.append(("formato_caderno", "o caderno usa uma folha menor que a da prancha."))
    return erros
