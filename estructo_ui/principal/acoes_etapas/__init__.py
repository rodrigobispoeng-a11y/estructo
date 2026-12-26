"""As ações dos comandos da janela principal, um arquivo por etapa da ribbon (I1 da revisão do código, 10/12/2026).
`registrar(janela, registro)` liga todas; o nome de método vira o método da janela, a função recebe a janela."""
from __future__ import annotations

from functools import partial

from estructo_ui.principal.acoes_etapas import e01_projeto
from estructo_ui.principal.acoes_etapas import e02_modelo
from estructo_ui.principal.acoes_etapas import e03_cargas
from estructo_ui.principal.acoes_etapas import e04_analise
from estructo_ui.principal.acoes_etapas import e05_dimensionamento
from estructo_ui.principal.acoes_etapas import e06_armaduras
from estructo_ui.principal.acoes_etapas import e07_documentacao
from estructo_ui.principal.acoes_etapas import e08_bim
from estructo_ui.principal.acoes_etapas import e09_geotecnia
from estructo_ui.principal.acoes_etapas import e11_ferramentas
from estructo_ui.principal.acoes_etapas import geral

MODULOS = (
    geral, e01_projeto, e02_modelo, e03_cargas, e04_analise, e05_dimensionamento,
    e06_armaduras, e07_documentacao, e08_bim, e09_geotecnia, e11_ferramentas,
)


def acoes():
    """(id, alvo) de todos os arquivos, na ordem das etapas."""
    for m in MODULOS:
        yield from m.ACOES


def registrar(janela, registro) -> None:
    for ident, alvo in acoes():
        if isinstance(alvo, str):
            registro.definir_acao(ident, getattr(janela, alvo))
        else:
            registro.definir_acao(ident, partial(alvo, janela))
