"""Etapa 10 da ribbon, «Protensão» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
botões novos de uma frente não colidirem com os das outras em `ribbon.py`). Sem Qt."""
from __future__ import annotations

from estructo_ui.ribbon_dados import AbaRibbon, Etapa, GrupoRibbon, _g

ETAPA = Etapa(10, "Protensão", "cabos", (
    AbaRibbon("Vigas protendidas", (
        # ids próprios: a protensão dentro do edifício segue em Dimensionamento › Protensão
        GrupoRibbon("Criar", (_g("protensao_isolada.viga", "Viga isolada", "viga_isolada",
                                 palavras=("VigaCalc", "FNSvigas", "protendida", "traçado dos cabos")),)),
        GrupoRibbon("Processar", (_g("protensao_isolada.perdas", "Perdas", "perdas",
                                     palavras=("atrito", "encunhamento", "fluência")),
                                  _g("protensao_isolada.dimensionar", "Dimensionar", "dimensionar_viga_isolada"))),
        GrupoRibbon("Relatório", (_g("protensao_isolada.detalhar", "Detalhar", "detalhar"),
                                  _g("protensao_isolada.memorial", "Memorial da viga isolada", "memorial"))),
    )),
))
