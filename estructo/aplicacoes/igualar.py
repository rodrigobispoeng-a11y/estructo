"""«Igualar elementos similares» (pedido do Eng. Rodrigo, 21/11/2026): as chaves de geometria e armação de cada tipo e a
diferença do `modelo.igualacao`. Sem Qt. Por padrão nada é igualado; os grupos têm até `igualacao.LIMITE` (5).

Item 9 da revisão de otimização (24/11/2026): as chaves vêm do contrato do detalhador (`detalhar.DETALHADORES`); o
tipo que registra `chaves_de_igualacao` ganha o botão sem código novo aqui (vigas desde 24/11/2026).
"""
from __future__ import annotations

from estructo.aplicacoes import detalhar as dtl
from estructo.modelo import igualacao

# tipo da aplicação do detalhe → tipo do «Detalhar elementos» (o editor mostra o botão para estes)
TIPO_DO_DETALHE = {a: t for t, d in dtl.DETALHADORES.items() if d.chaves_de_igualacao for a in d.igualaveis}


def chaves(projeto, edificio, tipo: str, proc=None) -> dict:
    """id → chave (elementos com a mesma chave podem sair no mesmo detalhe), pela mesma armação do detalhamento:
    a dimensionada do processamento `proc`, quando houver; senão a de partida."""
    d = dtl.DETALHADORES.get(tipo)
    if d is None or d.chaves_de_igualacao is None:
        raise ValueError(f"tipo sem igualação: {tipo}")
    return d.chaves_de_igualacao(dtl.Contexto.do_tipo(projeto, edificio, tipo, proc))


def diferenca(projeto, edificio, tipo: str, proc=None):
    """A diferença do botão: iguala os similares de `tipo` em grupos de até 5."""
    return igualacao.igualar(edificio, chaves(projeto, edificio, tipo, proc))
