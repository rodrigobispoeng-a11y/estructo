"""Etapa 7 da ribbon, «Documentação» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
botões novos de uma frente não colidirem com os das outras em `ribbon.py`). Sem Qt."""
from __future__ import annotations

from estructo_ui.ribbon_dados import AbaRibbon, Etapa, GrupoRibbon, _g, _p

ETAPA = Etapa(7, "Documentação", "pranchas", (
    AbaRibbon("Vistas", (GrupoRibbon("Criar", (_g("documentacao.vistas", "Vistas", "vistas",
                                                  palavras=("formas", "cortes", "elevações")),)),)),
    AbaRibbon("Folhas", (GrupoRibbon("Folhas", (_g("detalhamento.pranchas", "Pranchas", "pranchas",
                                                   palavras=("folhas",)),
                                                # D.2O.2 (DOC-13): folha na pasta Desenhos da planta
                                                _g("documentacao.criar_folha", "Criar folha", "criar_folha",
                                                   palavras=("prancha nova", "folha nova")),
                                                # D.2O.3 (DOC-05): critérios da distribuição automática
                                                _p("documentacao.criterios_pranchas", "Critérios de distribuição",
                                                   "criterios_pranchas", palavras=("margens", "selo", "caderno",
                                                                          "relação do aço", "resumo do aço")),
                                                # 25/11/2026: as folhas só nascem aqui, com escolha livre
                                                _g("documentacao.gerar_detalhamento", "Gerar detalhamento",
                                                   "detalhar", palavras=("montar folhas", "gerar folhas",
                                                                         "pranchas automáticas")),
                                                # 25/11/2026: nome padrão e formatos preferidos por conteúdo
                                                _p("documentacao.nomenclatura_folhas", "Nomenclatura das folhas",
                                                   "nomenclatura_folhas", palavras=("nome da folha", "formato",
                                                                          "A0", "A1", "tamanho da folha")),
                                                # G.10 (26/11/2026): cores e realismo das perspectivas da folha
                                                _p("documentacao.estilo_perspectivas", "Estilo das perspectivas",
                                                   "vista_iso", palavras=("perspectiva", "3D", "sombra",
                                                                          "realista", "textura", "sol")))),)),
    AbaRibbon("Anotar", (GrupoRibbon("Anotar", (_g("documentacao.cotas", "Cotas", "cotas"),
                                               _p("documentacao.textos", "Textos", "textos"))),
                         # D.2O.1 (ANO-01): pendências de revisão do edifício
                         GrupoRibbon("Revisão", (_g("documentacao.anotacoes", "Anotações", "anotacao",
                                                    palavras=("pendências", "dúvidas", "revisão")),)))),
    AbaRibbon("Tabelas", (GrupoRibbon("Tabelas", (_g("documentacao.lista_ferros", "Lista de ferros", "lista_ferros",
                                                     palavras=("quantitativos", "aço")),
                                                  # 13/12/2026: a planta de cargas do TQS na prancha de locação
                                                  _g("documentacao.planta_cargas", "Planta de cargas", "planta_cargas",
                                                     palavras=("tabela de cargas", "reações", "reações de apoio",
                                                               "cargas na fundação", "PORLID")))),)),
    AbaRibbon("Emitir", (GrupoRibbon("Emitir", (_g("documentacao.exportar", "Emitir folhas", "exportar",   # P.7l
                                                   palavras=("DWG", "DXF", "PDF", "plotar", "exportar", "revisão")),
                                                # P.7l1: a planta do pavimento como sai nas fôrmas (Ctrl+P)
                                                _p("documentacao.planta_dxf", "Planta de fôrmas em DXF", "exportar_dxf",
                                                   palavras=("DXF", "fôrmas", "planta", "LAYERST", "layer")),
                                                # D.2O.2 (DOC-02, MEM-01)
                                                _g("documentacao.lista_emissao", "Lista de emissão", "lista_emissao",
                                                   palavras=("revisão", "status", "emitida")),
                                                _g("documentacao.memorial", "Memorial de cálculo", "memorial",
                                                   palavras=("memorial do edifício", "relatório")))),
                         # G14V.2: o 3D e as folhas num HTML para cliente e obra
                         GrupoRibbon("Cliente e obra", (_g("documentacao.gerar_viewer", "Gerar viewer",
                                                           "gerar_viewer",
                                                           palavras=("cliente", "obra", "celular", "navegador",
                                                                     "HTML", "QR")),)))),
))
