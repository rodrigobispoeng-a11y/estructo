"""Etapa 8 da ribbon, «BIM» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
botões novos de uma frente não colidirem com os das outras em `ribbon.py`). Sem Qt."""
from __future__ import annotations

from estructo_ui.ribbon_dados import (
    AbaRibbon,
    Etapa,
    GrupoRibbon,
    _g,
    _grupo_editar_elementos,
    _p,
)

ETAPA = Etapa(8, "BIM", "vista3d", (
    AbaRibbon("IFC", (GrupoRibbon("IFC", (_g("bim.exportar_ifc", "Exportar IFC", "exportar_ifc"),
                                          _p("bim.importar_ifc", "Importar IFC", "importar_ifc"))),
                      # 28/11/2026 (Eng. Rodrigo): o 3D da estrutura em DXF
                      GrupoRibbon("DXF", (_g("bim.exportar_dxf_3d", "Exportar 3D em DXF", "exportar_dxf_3d",
                                             palavras=("3DFACE", "AutoCAD", "SketchUp", "Revit")),)))),
    AbaRibbon("Coordenação", (GrupoRibbon("Coordenação", (_g("bim.compatibilizacao", "Compatibilização",
                                                              "compatibilizacao",
                                                              palavras=("EST × HID", "EST × ARQ", "interferências")),
                                                           # 28/11/2026: estrutura × IFC das disciplinas
                                                           _p("bim.interferencias", "Interferências", "interferencia",
                                                              palavras=("clash", "conflitos", "tubos", "furos")),
                                                           _g("bim.bcf", "BCF", "bcf",
                                                              palavras=("conflitos", "coordenação")),
                                                           # 27/11/2026: capturas e anotações entram sozinhas
                                                           _g("bim.relatorio_compatibilizacao",
                                                              "Relatório de compatibilização", "relatorio_compat",
                                                              palavras=("PDF", "capturas", "marcações",
                                                                        "disciplinas")))),)),
    AbaRibbon("TQS", (GrupoRibbon("TQS", (_g("bim.importar_tqs", "Importar do TQS", "importar_tqs",
                                          palavras=("G04T", "baseline")),
                                       # T.5N2c (24/11/2026): armadura do TQS × armação calculada pelo Estructo
                                       _g("bim.conferir_tqs", "Conferir com o Estructo", "conferir_tqs",
                                          palavras=("TQS", "armadura", "peso de aço", "comparar")),
                                       # T.7 (29/11/2026): posições conferidas viram ferros do editor
                                       _p("bim.levar_tqs_editor", "Levar ao editor", "editar_ferro",
                                          palavras=("TQS", "armadura", "editor", "ferros", "posições",
                                                    "tabela de ferros")),
                                       # T.8 (05/12/2026): o desenho lido do DXF (sem DWG nativo) vira ferros
                                       _p("bim.promover_tqs", "Promover a ferros", "linha_em_ferro",
                                          palavras=("TQS", "DXF", "reserva", "desenho", "ferro inteligente",
                                                    "sem DWG")),
                                       # T.12 (26/11/2026): resultados do TQS × do Estructo (vigas, pilares, fundações)
                                       _g("bim.comparar_tqs", "Comparar resultados", "comparar_tqs",
                                          palavras=("TQS", "esforços", "reações", "As", "estribos",
                                                    "envoltória", "VGESFS", "RELGER", "LISPIL", "pilares")))),
                      # T.4d (29/11/2026): a fôrma importada × o FOR<nnnn>.DXF do TQS, em grupo próprio
                      # (no máximo 3 botões grandes por grupo, test_etapas)
                      GrupoRibbon("Fôrma", (_g("bim.conferir_forma_tqs", "Conferir a fôrma", "conferir_forma_tqs",
                                               palavras=("TQS", "fôrma", "forma", "FOR", "DXF", "cotas", "lajes",
                                                         "sapatas", "eixos", "conferir")),)),
                      # T.11c (27/11/2026, D-657): ida à V22 pelo DWG de fôrmas e roteiro de lançamento
                      GrupoRibbon("Para o TQS", (_g("bim.enviar_tqs", "Enviar ao TQS", "enviar_tqs",
                                                    palavras=("TQS", "exportar", "roteiro", "lançamento",
                                                              "ida")),
                                          # T.11f (27/11/2026): volta automática (conferência + resultados)
                                          _g("bim.trazer_tqs", "Trazer do TQS", "trazer_tqs",
                                             palavras=("TQS", "volta", "comparar", "resultados", "montagem",
                                                       "ciclo")),
                                          # T.11d (27/11/2026): o lançado no TQS × o edifício de origem
                                          _g("bim.conferir_montagem_tqs", "Conferir a montagem",
                                             "conferir_montagem_tqs",
                                             palavras=("TQS", "conferir", "geometria", "lançamento",
                                                       "ida", "LDF")))),
                      # PB.4 (06/12/2026): a volta do TQS atualiza o edifício de origem (no máximo 3 por grupo)
                      GrupoRibbon("Volta do TQS", (_g("bim.atualizar_original_tqs", "Atualizar o original",
                                                      "atualizar_original_tqs",
                                                      palavras=("TQS", "volta", "atualizar", "sincronizar",
                                                                "sem perda", "ponte")),)),)),
    # N.2 (PLANEJAMENTO 15.4, pedido de 10/11/2026): sólidos sem caráter estrutural, só para o IFC e a
    # compatibilização; criados na planta; Mover, Copiar, Rodar, Espelhar e Escalar são os da aba Modelo
    AbaRibbon("Volumetria", (
        GrupoRibbon("Sólidos", (_g("volumetria.caixa", "Caixa", "vol_caixa",
                                   palavras=("volumetria", "sólido", "bloco", "paralelepípedo")),
                                _g("volumetria.cilindro", "Cilindro", "vol_cilindro",
                                   palavras=("volumetria", "sólido", "tubo", "reservatório")),
                                _g("volumetria.cone", "Cone", "vol_cone",
                                   palavras=("volumetria", "sólido", "tronco de cone", "funil")))),
        GrupoRibbon("Perfis", (_g("volumetria.extrusao", "Extrusão", "vol_extrusao",
                                  palavras=("volumetria", "sólido", "prisma", "contorno")),
                               _g("volumetria.revolucao", "Revolução", "vol_revolucao",
                                  palavras=("volumetria", "sólido", "perfil", "girar perfil")),
                               _g("volumetria.varredura", "Caminho", "vol_varredura",          # N.4c1
                                  palavras=("volumetria", "sólido", "extrusão ao longo de caminho", "varredura",
                                            "corrimão", "rodapé")))),
        GrupoRibbon("Objetos", (_g("volumetria.parametrico", "Paramétrico", "vol_parametrico",     # N.4c2
                                   palavras=("volumetria", "objeto paramétrico", "biblioteca", "mesa",
                                             "reservatório", "guarda-corpo", "perfil metálico")),
                                _p("volumetria.selecionar_grupo", "Selecionar grupo", "semelhantes",   # N.4c3
                                   palavras=("grupo", "objeto paramétrico", "selecionar")),
                                _p("volumetria.desagrupar", "Desagrupar", "dividir",
                                   palavras=("grupo", "desagrupar", "explodir")))),
        _grupo_editar_elementos())),
))
