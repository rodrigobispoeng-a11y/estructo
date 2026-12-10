"""Ações dos comandos: etapa 5, «Dimensionamento».

I1 da revisão do código (10/12/2026): cada etapa registra os seus comandos num arquivo seu, e
`JanelaPrincipal._ligar_comandos` só percorre as listas; comando novo não toca mais a janela principal. Cada linha:
(id do comando, nome do método da janela) ou (id, função que recebe a janela)."""
from __future__ import annotations

ACOES = (
    ("dimensionamento.vigas.processar", "dimensionar_vigas"),
    ("dimensionamento.vigas.resultados", "mostrar_resultados_vigas"),
    ("dimensionamento.pilares.processar", "dimensionar_pilares"),  # fatia de pilares
    ("dimensionamento.pilares.resultados", "mostrar_resultados_pilares"),
    ("dimensionamento.fundacoes.processar", "dimensionar_fundacoes"),  # sapatas e blocos
    ("dimensionamento.fundacoes.resultados", "mostrar_resultados_fundacoes"),
    ("protensao.lajes", "abrir_lajes_protendidas"),  # LP.1b (05/12/2026)
)
