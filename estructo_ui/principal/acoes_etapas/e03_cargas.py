"""Ações dos comandos: etapa 3, «Cargas».

I1 da revisão do código (10/12/2026): cada etapa registra os seus comandos num arquivo seu, e
`JanelaPrincipal._ligar_comandos` só percorre as listas; comando novo não toca mais a janela principal. Cada linha:
(id do comando, nome do método da janela) ou (id, função que recebe a janela)."""
from __future__ import annotations

ACOES = (
    ("modelagem.carga_distribuida", "editar_cargas_do_elemento"),
    ("cargas.ler", "mostrar_somatorio_cargas"),
    ("modelagem.carga_pontual", lambda j: j.iniciar_anotacao("carga_pontual")),  # D-461
    ("cargas.plano_cobertura", lambda j: j.iniciar_anotacao("cobertura")),  # D-464
    ("cargas.impacto", lambda j: j.iniciar_anotacao("impacto_pilar")),  # D-465
    ("cargas.empuxo", lambda j: j.iniciar_anotacao("empuxo")),  # EMP.3 (D-2274)
    ("cargas.parede_laje", lambda j: j.iniciar_anotacao("parede_laje")),  # D-467
    ("cargas.linear_viga", lambda j: j.iniciar_anotacao("carga_viga")),  # D-467
    ("cargas.area_regiao", lambda j: j.iniciar_anotacao("carga_regiao")),  # D-468
    ("cargas.adicional_laje", lambda j: j.iniciar_anotacao("adicional_laje")),  # D-468
    ("cargas.reservatorio", lambda j: j.iniciar_anotacao("reservatorio")),  # D-470
    ("cargas.casos", "editar_casos_carga"),  # D-460
)
