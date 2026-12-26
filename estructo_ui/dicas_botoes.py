"""Explicação própria de cada comando do ribbon (pedido do Eng. Rodrigo, 27/11/2026: «aprimore os ícones, botões,
ícones de ajuda, explicações»; lote 2 da D-640). Completa `dicas_comandos.DICAS`, que tem a vez quando os dois
explicam o mesmo comando. Uma ou duas frases: o que o comando faz e o que o usuário faz em seguida."""
from __future__ import annotations

from estructo_ui.dicas_etapas import (
    analise, armaduras_documentacao, bim_geotecnia, cargas, dimensionamento, ferramentas, modelo, projeto,
    ver_contextuais,
)
from estructo_ui.dicas_etapas.comum import CTRL_Z, SEM_PROJETO  # noqa: F401 (reexportados)

# I2 (revisão do código, 10/12/2026): um arquivo de dicas por etapa em `dicas_etapas/`; a ordem é a de antes
DICAS_BOTOES = {
    **projeto.DICAS,
    **modelo.DICAS,
    **cargas.DICAS,
    **analise.DICAS,
    **dimensionamento.DICAS,
    **armaduras_documentacao.DICAS,
    **bim_geotecnia.DICAS,
    **ferramentas.DICAS,
    **ver_contextuais.DICAS,
}
