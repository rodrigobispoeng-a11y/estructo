"""Etapa 5 da ribbon, «Dimensionamento» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
botões novos de uma frente não colidirem com os das outras em `ribbon.py`). Sem Qt."""
from __future__ import annotations

from estructo_ui.ribbon_dados import (
    COEFICIENTES,
    Etapa,
    GrupoRibbon,
    _dimensionamento,
    _g,
)

ETAPA = Etapa(5, "Dimensionamento", "dimensionar_vigas", (
    _dimensionamento("vigas", "Vigas", "viga", COEFICIENTES + ("flecha_denominador",)),
    _dimensionamento("pilares", "Pilares", "pilar", COEFICIENTES),
    _dimensionamento("lajes", "Lajes", "laje", COEFICIENTES + ("flecha_denominador",)),
    _dimensionamento("fundacoes", "Fundações", "fundacoes", COEFICIENTES),
    _dimensionamento("outros", "Outros", "pavimentos", COEFICIENTES),
    _dimensionamento("protensao", "Protensão", "viga", COEFICIENTES, (
        GrupoRibbon("Dados", (_g("protensao.cabos", "Cabos", "cabos", palavras=("cordoalha",)),
                              # LP.1b (05/12/2026): editor de lajes protendidas do pavimento atual (RPU/RTE)
                              _g("protensao.lajes", "Lajes protendidas", "laje_protendida",
                                 palavras=("RPU", "RTE", "EAGLPRO", "editor de lajes protendidas",
                                           "região de protensão uniforme")))),),
        "protensao"),
))
