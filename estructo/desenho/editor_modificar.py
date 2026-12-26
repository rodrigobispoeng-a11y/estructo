"""Ferramentas do modelador que faltavam no editor de armaduras (pedido do Eng. Rodrigo, 24/11/2026): Selecionar
semelhantes e Detalhe típico. O Estender é `comandos_documento.estender` (ferramenta «Estender») e o Apagar é o
`comandos_documento.apagar_conjunto` do Delete. Sem Qt.

Semelhantes, como o «Selecionar semelhantes» do modelador (mesmo tipo e mesma seção do selecionado), no desenho:
- ferro: os ferros da mesma bitola e do mesmo aço;
- texto, cota, hachura e outras anotações: as do mesmo tipo no mesmo nível;
- linha, polilinha, círculo e arco: as do mesmo tipo no mesmo nível.
Só entram os objetos que se podem escolher (`livres`: os níveis visíveis e destravados do editor).
"""
from __future__ import annotations

import copy

from estructo.desenho import comandos_documento as cd
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd


def _assinatura(o: dd.ObjetoDesenho):
    if o.ferro is not None:
        return ("ferro", float(o.ferro.bitola), str(o.ferro.aco))
    if o.tabela is not None:
        return ("tabela",)
    if o.anotacao is not None:
        return ("anotacao", o.anotacao.tipo, o.nivel)
    return ("primitiva", o.primitiva.tipo, o.nivel)


def semelhantes(doc: dd.DocumentoDesenho, ids, livres=None) -> list[str]:
    """Os ids dos objetos semelhantes aos de `ids` (eles inclusive), na ordem do desenho. `livres`: os níveis que se
    podem escolher; None = os visíveis e destravados."""
    if livres is None:
        livres = {n.numero for n in doc.niveis if n.visivel and not n.travado}
    escolhidos = set(ids)
    alvo = {_assinatura(o) for o in doc.objetos if o.id in escolhidos}
    if not alvo:
        raise cd.ComandoRecusado("Selecione um objeto para achar os semelhantes")
    return [o.id for o in doc.objetos if o.nivel in livres and _assinatura(o) in alvo]


def objetos_do_detalhe(doc: dd.DocumentoDesenho, detalhe: dt.DetalheTipico, ponto, nivel: int) -> list:
    """O detalhe típico da biblioteca explodido no desenho, com o canto de baixo à esquerda (a base dele) no `ponto`:
    as linhas, as anotações e os ferros (o desenho deles, como na planta do modelador), no tamanho do papel da escala
    do documento (o fator da biblioteca, `detalhes_tipicos.fator`). Ficam soltos, no `nivel` (o «Desenho do usuário»)."""
    desenho = dt.desenho_de_insercao(detalhe, ponto)
    prims, anots = dt.expandir(desenho, float(doc.escala))
    saida = [dd.ObjetoDesenho(nivel, primitiva=p) for p in prims]
    for a, _original in anots:
        q = copy.deepcopy(a)
        q.id = dd.ObjetoDesenho(nivel).id        # um id novo por anotação (o da expansão é do detalhe na planta)
        saida.append(dd.ObjetoDesenho(nivel, anotacao=q))
    return saida


def inserir_detalhe(doc: dd.DocumentoDesenho, detalhe: dt.DetalheTipico, ponto, nivel: int) -> cd.DiferencaDocumento:
    objetos = objetos_do_detalhe(doc, detalhe, ponto, nivel)
    if not objetos:
        raise cd.ComandoRecusado(f"o detalhe «{detalhe.nome}» está vazio")
    return cd.criar(doc, objetos)
