"""«Igualar elementos similares» (pedido do Eng. Rodrigo, 21/11/2026, thread «Fluxo completo blocos»). Sem Qt.

Por padrão nenhum bloco, sapata ou pilar é igualado: cada um sai no seu detalhe. O botão do editor de armaduras chama
`igualar`, que junta os elementos com a mesma geometria e a mesma armação (a `chave` de cada um, calculada pela
aplicação do tipo: `blocos_do_modelo.chaves_de_igualacao` etc.) em grupos de no máximo `LIMITE` (5, para o título do
detalhe não ficar grande), na ordem natural dos nomes. Cada elemento do grupo guarda em `igualado` o id do primeiro;
o detalhe do grupo sai no nome dele («B1=B2=B3») e os outros ganham a tarja «Elemento IGUALADO» sobre o desenho
(`desenho.tarja_igualado`). `desfazer` limpa a igualação. Uma diferença só, com desfazer (PLANEJAMENTO 10.1).
"""
from __future__ import annotations

import re
from typing import Hashable

from estructo.modelo import comandos as cmd

LIMITE = 5


def _natural(nome: str):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", nome)]


def grupos(chaves: dict[str, Hashable], nomes: dict[str, str], limite: int = LIMITE) -> list[list[str]]:
    """Os grupos de ids (2 a `limite` cada) com a mesma chave, na ordem natural dos nomes; o que sobra de um grupo
    cheio abre outro; elemento sozinho não forma grupo."""
    por_chave: dict[Hashable, list[str]] = {}
    for ident in sorted(chaves, key=lambda i: _natural(nomes.get(i, i))):
        por_chave.setdefault(chaves[ident], []).append(ident)
    saida = []
    for ids in por_chave.values():
        for k in range(0, len(ids), limite):
            fatia = ids[k:k + limite]
            if len(fatia) > 1:
                saida.append(fatia)
    return saida


def _diferenca(edificio, novo: dict[str, str], descricao: str) -> cmd.Diferenca:
    alterados = []
    for ident, valor in novo.items():
        _t, _p, _i, obj = cmd.localizar(edificio, ident)
        if getattr(obj, "igualado", "") != valor:
            alterados += cmd.alterar(edificio, ident, igualado=valor).alterados
    return cmd.Diferenca(descricao, edificio.id, alterados=tuple(alterados))


def igualar(edificio, chaves: dict[str, Hashable], limite: int = LIMITE) -> cmd.Diferenca:
    """Diferença que iguala os elementos de `chaves` (id → chave de geometria e armação); os que não entram em grupo
    voltam ao detalhe próprio."""
    nomes = {i: cmd.localizar(edificio, i)[3].nome for i in chaves}
    novo = {i: "" for i in chaves}
    for g in grupos(chaves, nomes, limite):
        for i in g:
            novo[i] = g[0]
    return _diferenca(edificio, novo, "Igualar elementos similares")


def desfazer(edificio, ids) -> cmd.Diferenca:
    """Diferença que devolve cada elemento ao detalhe próprio."""
    return _diferenca(edificio, {i: "" for i in ids}, "Desfazer igualação")
