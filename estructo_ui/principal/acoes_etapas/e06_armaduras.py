"""Ações dos comandos: etapa 6, «Armaduras».

I1 da revisão do código (10/12/2026): cada etapa registra os seus comandos num arquivo seu, e
`JanelaPrincipal._ligar_comandos` só percorre as listas; comando novo não toca mais a janela principal. Cada linha:
(id do comando, nome do método da janela) ou (id, função que recebe a janela)."""
from __future__ import annotations

ACOES = (
    ("armaduras.muro", "abrir_muro"),  # P.6c5a
    ("armaduras.escada", "abrir_escada"),  # P.6g3
    ("armaduras.detalhar", "detalhar_elementos"),  # P.15a
    ("armaduras.otimizar_textos_lajes", "otimizar_textos_lajes"),  # PG.34
    ("detalhamento.armaduras", "abrir_armaduras_da_selecao"),  # pedido de 23/11/2026
    ("armaduras.sapata", "abrir_sapata"),  # P.6a3b
    ("armaduras.alavanca", "abrir_alavanca"),  # P.6a4d2c
)
