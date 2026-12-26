"""Ações dos comandos: etapa 9, «Geotecnia».

I1 da revisão do código (10/12/2026): cada etapa registra os seus comandos num arquivo seu, e
`JanelaPrincipal._ligar_comandos` só percorre as listas; comando novo não toca mais a janela principal. Cada linha:
(id do comando, nome do método da janela) ou (id, função que recebe a janela)."""
from __future__ import annotations

ACOES = (
    ("geotecnia.muro_arrimo", "iniciar_muro"),  # P.6c2
    ("geotecnia.cortina_estacas", "iniciar_cortina"),  # P.6h1
    ("piscinas.parede", "iniciar_parede"),  # PS.3b
    ("piscinas.criar", "criar_piscina"),  # PS.3b
    ("piscinas.corte", "iniciar_corte_piscina"),  # cortes em planta (28/11/2026 17h17)
    ("piscinas.calcular", "calcular_piscina"),  # PS.4
    ("piscinas.reservatorio", "abrir_calculadora_reservatorio"),  # RS.4
    ("geotecnia.sondagem", "iniciar_sondagem"),  # P.17f
    ("geotecnia.perfil_solo", "abrir_perfil_solo"),  # P.17f
    ("geotecnia.verificar", "calcular_muro_selecionado"),  # P.6c8d1
)
