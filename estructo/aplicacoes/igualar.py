"""«Igualar elementos similares» (pedido do Eng. Rodrigo, 21/11/2026): as chaves de geometria e armação de cada tipo e a
diferença do `modelo.igualacao`. Sem Qt. Por padrão nada é igualado; os grupos têm até `igualacao.LIMITE` (5)."""
from __future__ import annotations

from estructo.modelo import igualacao

# tipo da aplicação do detalhe → tipo do «Detalhar elementos»
TIPO_DO_DETALHE = {"bloco": "blocos", "sapata": "sapatas", "pilar": "pilares", "pilar_lance": "pilares"}


def chaves(projeto, edificio, tipo: str, proc=None) -> dict:
    """id → chave (elementos com a mesma chave podem sair no mesmo detalhe), pela mesma armação do detalhamento:
    a dimensionada do processamento `proc`, quando houver; senão a de partida."""
    criterios = getattr(projeto, "criterios", ()) or ()
    if tipo == "blocos":
        from estructo.aplicacoes import blocos_do_modelo as bm
        saida = {}
        for pav in edificio.pavimentos:
            if getattr(pav, "blocos", None):
                saida.update({i: (pav.id, c) for i, c in bm.chaves_de_igualacao(edificio, pav, criterios, proc).items()})
        return saida
    if tipo == "sapatas":
        from estructo.aplicacoes import detalhar as dtl
        return dtl.chaves_sapatas(edificio, proc)
    if tipo == "pilares":
        from estructo import criterios as cr
        from estructo.aplicacoes import pilares_do_modelo as pm
        traspasse = cr.valor_efetivo("pilares_estribos_traspasse", criterios, edificio.norma,
                                     edificio=edificio.id).valor
        res, esf = (proc.resultados, proc.esforcos) if proc is not None else (None, None)
        return pm.chaves_de_igualacao(edificio, res, esf, traspasse, pm.opcoes_de_arranque(projeto, edificio))
    raise ValueError(f"tipo sem igualação: {tipo}")


def diferenca(projeto, edificio, tipo: str, proc=None):
    """A diferença do botão: iguala os similares de `tipo` em grupos de até 5."""
    return igualacao.igualar(edificio, chaves(projeto, edificio, tipo, proc))
