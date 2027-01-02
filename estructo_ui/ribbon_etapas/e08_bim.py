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

# R.13 (24/12/2026): «IFC» (3 comandos) e «Coordenação» (4) numa aba só
ETAPA = Etapa(8, "BIM", "vista3d", (
    AbaRibbon("IFC e coordenação", (GrupoRibbon("IFC", (_g("bim.exportar_ifc", "Exportar IFC", "exportar_ifc"),
                                          _p("bim.importar_ifc", "Importar IFC", "importar_ifc"),
                                          # 25/12/2026 (MET.22d): o IFC de fabricação vira um edifício metálico; 01/01/2027 (IFC.1): o de concreto também
                                          _p("bim.edificio_do_ifc", "Montar edifício do IFC", "novo_edificio",
                                             palavras=("edifício metálico do IFC", "concreto armado", "pré-moldado", "importar edifício", "escadas", "rampas", "contenções", "aço", "fabricação", "estrutura metálica", "TecnoMETAL", "Tekla")))),
                      # 28/11/2026 (Eng. Rodrigo): o 3D da estrutura em DXF
                      GrupoRibbon("DXF", (_g("bim.exportar_dxf_3d", "Exportar 3D em DXF", "exportar_dxf_3d",
                                             palavras=("3DFACE", "AutoCAD", "SketchUp", "Revit")),)),
                      GrupoRibbon("Coordenação", (_g("bim.compatibilizacao", "Compatibilização",
                                                              "compatibilizacao",
                                                              palavras=("EST × HID", "EST × ARQ", "interferências")),
                                                           _g("bim.bcf", "BCF", "bcf",
                                                              palavras=("conflitos", "coordenação")),
                                                           # 27/11/2026: capturas e anotações entram sozinhas
                                                           _g("bim.relatorio_compatibilizacao",
                                                              "Relatório de compatibilização", "relatorio_compat",
                                                              palavras=("PDF", "capturas", "marcações",
                                                                        "disciplinas")),
                                                           # 28/11/2026: estrutura × IFC das disciplinas
                                                           _p("bim.interferencias", "Interferências", "interferencia",
                                                              palavras=("clash", "conflitos", "tubos", "furos")))),)),
    # 11/12/2026 (Eng. Rodrigo, «esses menus do TQS ficaram confusos»): a aba em dois caminhos, cada um da esquerda
    # para a direita na ordem dos passos. «Obra feita no TQS»: trazer um projeto pronto do TQS e conferir; «Armaduras do
    # TQS»: usar os ferros dele; «Calcular no TQS»: este edifício vai ao TQS, volta com os resultados e as mudanças.
    # No máximo 3 botões grandes por grupo (test_etapas).
    AbaRibbon("TQS", (
        GrupoRibbon("Obra feita no TQS", (
            _g("bim.importar_tqs", "Importar obra do TQS", "importar_tqs", palavras=("G04T", "baseline", "abrir")),
            # T.4d (29/11/2026): a fôrma importada × o FOR<nnnn>.DXF do TQS
            _g("bim.conferir_forma_tqs", "Conferir fôrma", "conferir_forma_tqs",
               palavras=("TQS", "fôrma", "forma", "FOR", "DXF", "cotas", "lajes", "sapatas", "eixos", "conferir")),
            # T.5N2c (24/11/2026): armadura do TQS × armação calculada pelo Estructo
            _g("bim.conferir_tqs", "Conferir aço", "conferir_tqs",
               palavras=("TQS", "armadura", "peso de aço", "comparar", "conferir com o Estructo")))),
        GrupoRibbon("Armaduras do TQS", (
            # T.7 (29/11/2026): posições conferidas viram ferros do editor
            _g("bim.levar_tqs_editor", "Ferros no editor", "editar_ferro",
               palavras=("TQS", "armadura", "editor", "ferros", "posições", "tabela de ferros", "levar ao editor")),
            # T.8 (05/12/2026): o desenho lido do DXF (sem DWG nativo) vira ferros
            _g("bim.promover_tqs", "Desenho em ferros", "linha_em_ferro",
               palavras=("TQS", "DXF", "reserva", "desenho", "ferro inteligente", "sem DWG", "promover")))),
        GrupoRibbon("Calcular no TQS", (
            # T.11c (27/11/2026, D-657): ida ao TQS pelo DXF de fôrmas e roteiro de lançamento
            _g("bim.enviar_tqs", "Enviar ao TQS", "enviar_tqs",
               palavras=("TQS", "exportar", "roteiro", "lançamento", "ida")),
            # T.11f (27/11/2026): volta automática (conferência da montagem + comparação de resultados)
            _g("bim.trazer_tqs", "Trazer resultados", "trazer_tqs",
               palavras=("TQS", "volta", "comparar", "resultados", "montagem", "ciclo", "trazer do TQS")),
            # PB.4 (06/12/2026): a volta do TQS atualiza este edifício com o que mudou lá
            _g("bim.atualizar_original_tqs", "Atualizar edifício", "atualizar_original_tqs",
               palavras=("TQS", "volta", "atualizar", "sincronizar", "sem perda", "ponte", "original")),
            # T.11d (27/11/2026) e T.12 (26/11/2026): as duas conferências avulsas da ida e volta
            _p("bim.conferir_montagem_tqs", "Conferir montagem", "conferir_montagem_tqs",
               palavras=("TQS", "conferir", "geometria", "lançamento", "ida", "LDF")),
            _p("bim.comparar_tqs", "Comparar resultados", "comparar_tqs",
               palavras=("TQS", "esforços", "reações", "As", "estribos", "envoltória", "VGESFS", "RELGER",
                         "LISPIL", "pilares")))),)),
    # TK.1 (pedido do Eng. Rodrigo em 25/12/2026): a ponte com o Tekla Structures aberto neste computador
    AbaRibbon("Tekla", (
        GrupoRibbon("Tekla Structures", (
            _g("bim.importar_tekla", "Importar do Tekla", "importar_tekla",
               palavras=("Tekla", "Structures", "abrir modelo", "ler modelo", "ponte")),
            # TK.2: o que mudou lá entra neste edifício
            _g("bim.atualizar_tekla", "Atualizar pelo Tekla", "atualizar_tekla",
               palavras=("Tekla", "Structures", "volta", "sincronizar", "comparar modelo", "ponte")),
            _g("bim.enviar_tekla", "Enviar ao Tekla", "enviar_tekla",
               palavras=("Tekla", "Structures", "exportar", "atualizar modelo", "ponte")))),)),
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
                                _g("volumetria.trelica", "Treliça", "vol_trelica",                   # N.7b
                                   palavras=("volumetria", "treliça", "cobertura", "tesoura", "telhado", "pratt",
                                             "howe", "warren", "fink")),
                                _p("volumetria.selecionar_grupo", "Selecionar grupo", "semelhantes",   # N.4c3
                                   palavras=("grupo", "objeto paramétrico", "selecionar")),
                                _p("volumetria.desagrupar", "Desagrupar", "dividir",
                                   palavras=("grupo", "desagrupar", "explodir")))),
        GrupoRibbon("Operações", (_g("volumetria.uniao", "União", "vol_uniao",                       # N.5
                                     palavras=("volumetria", "booleana", "somar sólidos", "unir")),
                                  _g("volumetria.diferenca", "Diferença", "vol_diferenca",
                                     palavras=("volumetria", "booleana", "subtrair", "furo", "recortar")),
                                  _g("volumetria.intersecao", "Interseção", "vol_intersecao",
                                     palavras=("volumetria", "booleana", "parte comum")),
                                  _p("volumetria.separar", "Separar", "vol_separar",
                                     palavras=("volumetria", "desfazer operação", "sólidos de origem")))),
        _grupo_editar_elementos())),
))
