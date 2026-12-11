"""Etapa 6 da ribbon, «Armaduras» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
botões novos de uma frente não colidirem com os das outras em `ribbon.py`). Sem Qt."""
from __future__ import annotations

from estructo_ui.ribbon_dados import AbaRibbon, Etapa, GrupoRibbon, _g, _p

ETAPA = Etapa(6, "Armaduras", "armaduras", (
    AbaRibbon("Editor", (
        GrupoRibbon("Editor", (_g("detalhamento.armaduras", "Armaduras", "armaduras", palavras=("barras", "ferros")),
                               # P.15a: os detalhes de todos os elementos do edifício pelas aplicações
                               _g("armaduras.detalhar", "Detalhar elementos", "detalhar",
                                  palavras=("gerar detalhes", "detalhamento", "pilares", "blocos", "sapatas",
                                            "escadas")),
                               # PG.34: as plantas de lajes do processamento global com o arranjo fino dos textos
                               _g("armaduras.otimizar_textos_lajes", "Otimizar textos das lajes",
                                  "otimizar_textos_lajes", palavras=("textos", "sobreposição", "lajes", "chamadas",
                                                                      "arranjo")))),
        # P.6a3b: aplicações da família no editor gráfico
        GrupoRibbon("Aplicações", (_g("armaduras.sapata", "Sapata", "sapata",
                                      palavras=("SapataCalc", "fundação", "malha", "detalhamento")),
                                   # P.6a4d2c: sapata de divisa com viga alavanca
                                   _g("armaduras.alavanca", "Viga alavanca", "viga_alavanca",
                                      palavras=("SapataCalc", "divisa", "viga de equilíbrio", "fundação")),
                                   # P.6c5a: o muro escolhido na planta, com o arranjo do cálculo
                                   _g("armaduras.muro", "Muro", "muro_arrimo",
                                      palavras=("MuroCalc", "muro de arrimo", "detalhamento", "contenção")),
                                   # P.6g3: a escada escolhida na planta, com o arranjo editável
                                   _p("armaduras.escada", "Escada", "escada",
                                      palavras=("lance", "degraus", "detalhamento")))),
    )),
    AbaRibbon("Colisões", (
        GrupoRibbon("Verificar", (_g("armaduras.colisoes", "Verificar colisões", "colisoes"),)),
    )),
    AbaRibbon("Revisão", (
        GrupoRibbon("Revisão", (_g("armaduras.reconciliar", "Reconciliar", "reconciliar",
                                   palavras=("novo cálculo",)),)),
    )),
))
