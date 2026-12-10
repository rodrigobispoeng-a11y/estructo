"""Etapa 4 da ribbon, «Análise» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
botões novos de uma frente não colidirem com os das outras em `ribbon.py`). Sem Qt."""
from __future__ import annotations

from estructo_ui.ribbon_dados import RIGIDEZ, AbaRibbon, Etapa, GrupoRibbon, _g, _p

ETAPA = Etapa(4, "Análise", "resultados", (
    AbaRibbon("Modelos", (
        GrupoRibbon("Processar", (_g("analise.processar", "Processamento global", "processar_global",
                                     palavras=("processar", "calcular", "F5")),
                                  _p("analise.modelo_analitico", "Modelo analítico", "modelo_analitico",
                                     palavras=("pórtico", "grelha"))),
                    RIGIDEZ),
    )),
    AbaRibbon("Resultados", (
        GrupoRibbon("Resultados", (_g("analise.visualizador_esforcos", "Visualizador de esforços",
                                      "visualizador_esforcos",
                                      palavras=("pórtico", "grelha", "3D", "diagramas", "deformada", "TQS")),
                                   _g("analise.diagramas", "Diagramas", "diagramas", palavras=("esforços",)),
                                   _p("analise.deformada", "Deformada", "deformada"),
                                   _p("analise.reacoes", "Reações", "reacoes"),
                                   _p("analise.diagramas_viga", "Diagramas da viga", "diagramas_viga",
                                      palavras=("viga isolada", "esforços da viga", "combinação")))),
        # R.1 (28/11/2026): janela única de relatórios (validação por grupo, resumo estrutural e de materiais)
        GrupoRibbon("Relatório", (_g("analise.relatorios", "Relatórios", "relatorios",
                                     palavras=("validar", "conferir", "aproveitamento", "taxa de armadura",
                                               "resumo estrutural", "RESDES", "relatório de pilares")),)),
    )),
    AbaRibbon("Estabilidade", (
        GrupoRibbon("Estabilidade", (_g("analise.estabilidade", "Estabilidade global", "estabilidade",
                                        palavras=("gama z", "γz", "alfa")),), ("gama_z_nos_fixos",) + RIGIDEZ),
    )),
))
