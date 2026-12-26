"""AS.5 (D-3633): o guarda-corpo metálico não é barra do pórtico; o peso dele vai às vigas e às barras em que se apoia, no caso Permanente."""
from __future__ import annotations

import math


def pesos(edificio) -> dict[str, float]:
    """{id da viga ou da barra de apoio: kN}: o peso de cada guarda-corpo, tubos e chapas, repartido pelo comprimento dos apoios dele."""
    from estructo.aco.materiais import PESO_ESPECIFICO
    from estructo.aco.secoes import secao
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo.conjuntos_metalicos import GUARDA_CORPO
    from estructo.modelo.macros_escada import peso
    from estructo.modelo.macros_guarda_corpo import ids_dos_apoios
    from estructo.modelo.perfis_metalicos import catalogo
    conjuntos = [c for c in edificio.conjuntos_metalicos if c.tipo == GUARDA_CORPO]
    if not conjuntos:
        return {}
    barras, chapas = {b.id: b for b in edificio.barras_metalicas}, {c.id: c for c in edificio.chapas_metalicas}
    vigas = {v.id: v for p in edificio.pavimentos for v in p.vigas}
    saida: dict[str, float] = {}
    for c in conjuntos:
        minhas = [barras[i] for i in c.barras.values() if i in barras and barras[i].perfil in catalogo()]
        total = sum(secao(b.perfil).area * b.comprimento for b in minhas) * PESO_ESPECIFICO + peso([chapas[i] for i in c.criadas.values() if i in chapas])
        apoios = {}
        for i in sorted(ids_dos_apoios(c, edificio.conjuntos_metalicos)):
            if i in barras and barras[i].funcao != bm.GUARDA_CORPO:
                apoios[i] = barras[i].comprimento
            elif i in vigas:
                apoios[i] = sum(math.dist(p, q) for p, q in zip(vigas[i].pontos, vigas[i].pontos[1:]))
        soma = sum(apoios.values())
        for i, comp in apoios.items():
            saida[i] = saida.get(i, 0.0) + total * comp / soma
    return saida


def soltos(edificio) -> list:
    """As barras de guarda-corpo que não são de macro nenhuma: ninguém sabe onde elas pesam."""
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo.conjuntos_metalicos import GUARDA_CORPO
    meus = {i for c in edificio.conjuntos_metalicos if c.tipo == GUARDA_CORPO for i in c.barras.values()}
    return [b for b in edificio.barras_metalicas if b.funcao == bm.GUARDA_CORPO and b.id not in meus]
