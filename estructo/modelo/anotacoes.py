"""Anotações e compatibilização por edifício (pedidos ANO-01 e ANO-04 de 07/11/2026). Sem Qt e sem cálculo.

Uma anotação é uma pendência de revisão: nasce de uma captura de tela (modelador, vista 3D, detalhamento
de elemento ou prancha; a captura em si entra com as vistas no G02) e guarda categoria, descrição, data,
autor e status. A compatibilização usa a mesma mecânica, separada por disciplina (EST × ARQ, EST × HID…):
uma anotação com disciplina preenchida pertence à compatibilização daquela disciplina.
A auditoria final (ANO-02, PLANEJAMENTO 7.5) e o relatório para outras disciplinas (ANO-03, G11A) vêm depois.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id

CATEGORIAS_ANOTACAO = ("Dúvida", "Correção", "Verificação", "Informação ao cliente", "Outra")
STATUS_ANOTACAO = ("Pendente", "Em análise", "Resolvida", "Cancelada")
STATUS_ABERTOS = ("Pendente", "Em análise")
ORIGENS_ANOTACAO = ("Modelador", "Vista 3D", "Detalhamento de elemento", "Prancha", "Outra")
# Disciplinas da compatibilização (ANO-04): sempre a estrutura contra outra disciplina
DISCIPLINAS = ("EST × ARQ", "EST × HID", "EST × ELE", "EST × CLI", "EST × INC", "EST × FUN")
DESCRICAO_DISCIPLINA = {
    "EST × ARQ": "arquitetura", "EST × HID": "hidrossanitário", "EST × ELE": "elétrica",
    "EST × CLI": "climatização", "EST × INC": "prevenção de incêndio", "EST × FUN": "fundações e geotecnia",
}


@dataclass
class Anotacao:
    titulo: str = ""
    descricao: str = ""
    categoria: str = CATEGORIAS_ANOTACAO[0]
    status: str = STATUS_ANOTACAO[0]
    autor: str = ""
    data: str = ""                 # dd/mm/aaaa, como no resto do projeto
    origem: str = ORIGENS_ANOTACAO[0]
    disciplina: str = ""           # vazio = anotação interna; uma de DISCIPLINAS = compatibilização
    elemento: str = ""             # título do elemento citado (P1, V12…), opcional
    pavimento_id: str = ""         # planta da anotação, opcional
    captura: str = ""              # caminho da captura de tela (G02)
    id: str = field(default_factory=_novo_id)

    @property
    def aberta(self) -> bool:
        return self.status in STATUS_ABERTOS


def validar_anotacao(a: Anotacao) -> list[str]:
    erros = []
    textos = ("titulo", "descricao", "categoria", "status", "autor", "data", "origem", "disciplina",
              "elemento", "pavimento_id", "captura")
    tipos_errados = [c for c in textos if not isinstance(getattr(a, c), str)]
    if tipos_errados:
        return [f"Anotação com campos que deveriam ser texto: {', '.join(tipos_errados)}."]
    if not a.titulo.strip():
        erros.append("Anotação sem título.")
    for campo, lista in (("categoria", CATEGORIAS_ANOTACAO), ("status", STATUS_ANOTACAO),
                         ("origem", ORIGENS_ANOTACAO)):
        if getattr(a, campo) not in lista:
            erros.append(f"{a.titulo or 'Anotação'}: {campo} desconhecido ({getattr(a, campo)}).")
    if a.disciplina and a.disciplina not in DISCIPLINAS:
        erros.append(f"{a.titulo or 'Anotação'}: disciplina desconhecida ({a.disciplina}).")
    return erros


def da_area(anotacoes: list[Anotacao], disciplina: str = "") -> list[Anotacao]:
    """Anotações internas (disciplina vazia) ou da compatibilização de uma disciplina."""
    return [a for a in anotacoes if a.disciplina == disciplina]


def contagem_por_status(anotacoes: list[Anotacao]) -> dict[str, int]:
    return {s: sum(a.status == s for a in anotacoes) for s in STATUS_ANOTACAO}


def abertas(anotacoes: list[Anotacao]) -> list[Anotacao]:
    return [a for a in anotacoes if a.aberta]
