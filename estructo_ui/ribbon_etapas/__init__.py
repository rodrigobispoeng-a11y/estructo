"""As etapas da ribbon, uma por arquivo (I2 da revisão do código, 10/12/2026). A ordem é a do número da etapa;
`ribbon.ETAPAS` vem daqui. Etapa nova: arquivo novo e a linha na tupla abaixo."""
from __future__ import annotations

from estructo_ui.ribbon_dados import Etapa
from estructo_ui.ribbon_etapas import (
    e01_projeto,
    e02_modelo,
    e03_cargas,
    e04_analise,
    e05_dimensionamento,
    e06_armaduras,
    e07_documentacao,
    e08_bim,
    e09_geotecnia,
    e10_protensao,
    e11_ferramentas,
)

ETAPAS: tuple[Etapa, ...] = (
    e01_projeto.ETAPA,
    e02_modelo.ETAPA,
    e03_cargas.ETAPA,
    e04_analise.ETAPA,
    e05_dimensionamento.ETAPA,
    e06_armaduras.ETAPA,
    e07_documentacao.ETAPA,
    e08_bim.ETAPA,
    e09_geotecnia.ETAPA,
    e10_protensao.ETAPA,
    e11_ferramentas.ETAPA,
)
