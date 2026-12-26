"""Etapa 4 da ribbon, «Análise» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
botões novos de uma frente não colidirem com os das outras em `ribbon.py`). Sem Qt."""
from __future__ import annotations

from estructo_ui.ribbon_dados import RIGIDEZ, AbaRibbon, Etapa, GrupoRibbon, _g, _p

# R.13 (24/12/2026): Modelos (3 comandos), Estabilidade (2) e Resultados (6) numa aba só, na ordem do trabalho
ETAPA = Etapa(4, "Análise", "resultados", (
    AbaRibbon("Análise", (
        GrupoRibbon("Processar", (_g("analise.processar", "Processamento global", "processar_global",
                                     palavras=("processar", "calcular", "F5")),
                                  _p("analise.modelo_analitico", "Modelo analítico", "modelo_analitico",
                                     palavras=("pórtico", "grelha"))),
                    RIGIDEZ),
        # SE.7 (24/12/2026): estacas e molas do solo resolvidas com o edifício
        GrupoRibbon("Fundação e solo", (_g("analise.interacao_solo", "Interação solo-estrutura", "interacao_solo",
                                           palavras=("SISEs", "molas do solo", "CRV", "CRH", "recalque", "estacas", "sondagem",
                                                     "fundação discretizada")),),
                    ("portico_molas_dos_blocos", "portico_molas_sondagens", "portico_molas_iteracoes", "portico_bloco_das_estacas",
                     "portico_sapatas_no_solo", "portico_radier_estacas_inercia",
                     "portico_molas_vertical_minimo", "portico_molas_vertical_maximo", "portico_molas_vertical_portico",
                     "portico_molas_horizontal_minimo", "portico_molas_horizontal_maximo", "portico_molas_horizontal_portico")),
        GrupoRibbon("Estabilidade", (_g("analise.estabilidade", "Estabilidade global", "estabilidade",
                                        palavras=("gama z", "γz", "alfa")),
                                     # NLFG.2 (VI.12): o pórtico com a rigidez da armadura detalhada
                                     _g("analise.nlfg", "Pórtico não linear", "portico_nao_linear",
                                        palavras=("NLFG", "NLF", "NLG", "não linearidade física", "2ª ordem",
                                                  "rigidez secante", "N-M-1/r"))),
                    ("gama_z_nos_fixos", "nlfg_compr_viga", "nlfg_compr_pilar", "nlfg_curva_obliqua",
                     "nlfg_momento_por_gama_f3", "nlfg_voltas_rigidez", "nlfg_fluencia", "nlfg_desaprumo_x",
                     "nlfg_desaprumo_y", "nlfg_momento_minimo", "nlfg_multiplicador_vigas",
                     "nlfg_multiplicador_pilares") + RIGIDEZ),
        GrupoRibbon("Resultados", (_g("analise.visualizador_esforcos", "Visualizador de esforços",
                                      "visualizador_esforcos",
                                      palavras=("pórtico", "grelha", "3D", "diagramas", "deformada", "TQS")),
                                   _g("analise.diagramas", "Diagramas", "diagramas", palavras=("esforços",)),
                                   _p("analise.deformada", "Deformada", "deformada"),
                                   _p("analise.reacoes", "Reações", "reacoes"),
                                   _p("analise.diagramas_viga", "Diagramas da viga", "diagramas_viga",
                                      palavras=("viga isolada", "esforços da viga", "combinação")))),
        GrupoRibbon("Aço", (_g("metalica.otimizar_perfis", "Otimizar perfis", "otimizar_perfis",       # MET.21b
                               palavras=("perfil mais leve", "trocar perfil", "aço", "peso", "aproveitamento", "NBR 8800")),)),
        # R.1 (28/11/2026): janela única de relatórios (validação por grupo, resumo estrutural e de materiais)
        GrupoRibbon("Relatório", (_g("analise.relatorios", "Relatórios", "relatorios",
                                     palavras=("validar", "conferir", "aproveitamento", "taxa de armadura",
                                               "resumo estrutural", "RESDES", "relatório de pilares")),)),
    )),
))
