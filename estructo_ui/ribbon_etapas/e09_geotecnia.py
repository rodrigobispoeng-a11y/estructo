"""Etapa 9 da ribbon, «Geotecnia» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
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

# Etapas 9 e 10 (TIP-02, TIP-03; decisão do Eng. Rodrigo em 07/11/2026: sempre visíveis, ADR-0003 rev. 3).
# Casca: os comandos avisam "em construção" até os motores do G13 (MuroCalc, FNSvigas/VigaCalc).
ETAPA = Etapa(9, "Geotecnia", "fundacoes", (
    AbaRibbon("Sondagens", (GrupoRibbon("Criar", (_g("geotecnia.sondagem", "Sondagem", "sondagem",
                                                     palavras=("SPT", "perfil do solo", "NSPT")),
                                                  _p("geotecnia.perfil_solo", "Perfil do solo", "perfil_solo"))),
                            _grupo_editar_elementos())),
    AbaRibbon("Contenções", (
        GrupoRibbon("Criar", (_g("geotecnia.muro_arrimo", "Muro de arrimo", "muro_arrimo",
                                 palavras=("MuroCalc", "muro em L", "empuxo")),
                              _g("geotecnia.cortina_estacas", "Cortina de estacas", "cortina_estacas",
                                 palavras=("contenção", "estacas justapostas")))),
        GrupoRibbon("Processar", (_g("geotecnia.verificar", "Calcular muro", "verificar_contencao",   # P.6c8d1
                                     palavras=("tombamento", "deslizamento", "estabilidade", "muro selecionado",
                                               "armadura do muro")),)),
        GrupoRibbon("Relatório", (_g("geotecnia.memorial", "Memorial da contenção", "memorial"),)),
        _grupo_editar_elementos(),
    )),
    AbaRibbon("Piscinas", (       # PS.3b (pedido do Eng. Rodrigo, 28/11/2026): paredes e lajes com desnível
        GrupoRibbon("Criar", (_g("piscinas.parede", "Parede de concreto", "parede_piscina",
                                 palavras=("piscina", "reservatório enterrado", "parede")),
                              _g("piscinas.criar", "Criar piscina", "piscina",
                                 palavras=("piscina", "agrupar paredes e lajes", "enchimento", "banco")),
                              _g("piscinas.corte", "Corte da piscina", "corte_piscina",
                                 palavras=("piscina", "corte", "seção", "posição do corte")))),
        GrupoRibbon("Reservatórios", (_g("piscinas.reservatorio", "Lançar reservatório", "reservatorio",
                                         palavras=("caixa d'água", "cisterna", "enterrado", "suspenso", "células")),)),
        GrupoRibbon("Processar", (_g("piscinas.calcular", "Calcular piscina", "calcular_piscina",
                                     palavras=("tensões no solo", "laje elástica", "flutuação", "estanqueidade",
                                               "armadura da piscina")),)),
        _grupo_editar_elementos(),
    )),
))
