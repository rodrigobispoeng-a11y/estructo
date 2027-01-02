"""Ações dos comandos: etapa 4, «Análise».

I1 da revisão do código (10/12/2026): cada etapa registra os seus comandos num arquivo seu, e
`JanelaPrincipal._ligar_comandos` só percorre as listas; comando novo não toca mais a janela principal. Cada linha:
(id do comando, nome do método da janela) ou (id, função que recebe a janela)."""
from __future__ import annotations

ACOES = (
    ("analise.modelo_analitico", "abrir_modelo_analitico"),
    ("analise.visualizador_esforcos", "abrir_visualizador_esforcos"),  # TQS vs Estructo, 27/11
    ("analise.estabilidade", "abrir_estabilidade_global"),  # S.11c2
    ("analise.interacao_solo", "abrir_interacao_solo"),  # SE.7
    ("analise.nlfg", "abrir_portico_nao_linear"),  # NLFG.2 (VI.12)
    # a grelha do pavimento atual no visualizador de esforços (02/01/2027) e dimensionamento das vigas pela grelha
    ("analise.diagramas", lambda j: j.abrir_visualizador_grelha("My")),
    ("analise.deformada", lambda j: j.abrir_visualizador_grelha("D")),
    ("analise.reacoes", lambda j: j.abrir_visualizador_grelha("R")),
    ("analise.diagramas_viga", "abrir_diagramas_viga"),
    ("analise.relatorios", lambda j: j.mostrar_relatorios()),  # R.1 (28/11/2026)
    ("analise.processar", "processar"),
    ("metalica.otimizar_perfis", "abrir_otimizar_perfis"),  # MET.21b
)
