"""AS.5 (D-3633) e AS.10 (D-3712): o guarda-corpo e a escada marinheiro não são barras do pórtico; o peso deles vai às peças de aço ou às vigas em
que se apoiam, no caso Permanente."""
from __future__ import annotations

import math
from collections import Counter


def pesos(edificio) -> dict[str, float]:
    """{id da viga, do pilar ou da barra de apoio: kN}: o peso de cada guarda-corpo, tubos e chapas, repartido pelo comprimento dos apoios dele; o
    da escada marinheiro, por igual entre as fixações."""
    from estructo.modelo.conjuntos_metalicos import GUARDA_CORPO, MARINHEIRO
    conjuntos = [c for c in edificio.conjuntos_metalicos if c.tipo in (GUARDA_CORPO, MARINHEIRO)]
    if not conjuntos:
        return {}
    barras, chapas = {b.id: b for b in edificio.barras_metalicas}, {c.id: c for c in edificio.chapas_metalicas}
    vigas = {v.id: v for p in edificio.pavimentos for v in p.vigas}
    saida: dict[str, float] = {}
    for c in conjuntos:
        total = peso_da_macro(c, barras, chapas)
        if c.tipo == MARINHEIRO:
            apoios = Counter(_fixacoes(c, edificio))
        else:
            apoios = _apoios(c, edificio, barras, vigas)
        soma = sum(apoios.values())
        for i, comp in apoios.items():
            saida[i] = saida.get(i, 0.0) + total * comp / soma
    return saida


def _fixacoes(c, edificio) -> list[str]:
    """Os ids dos perfis em que a escada marinheiro se prende onde ela está agora, um por fixação; a copiada ou movida pode não ser a de `c.base`."""
    from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, conferir
    from estructo.modelo.macros_marinheiro import resolver
    if not c.base:
        return []
    try:
        return [f.id for f in resolver(c, conferir(c.tipo, c.parametros), edificio).fixacoes if f.id]
    except ConjuntoInvalido:                                 # saiu de perto de qualquer perfil: ver `soltos`
        return []


def peso_da_macro(c, barras: dict, chapas: dict) -> float:
    from estructo.aco.materiais import PESO_ESPECIFICO
    from estructo.aco.secoes import secao
    from estructo.modelo.macros_escada import peso
    from estructo.modelo.perfis_metalicos import catalogo
    minhas = [barras[i] for i in c.barras.values() if i in barras and barras[i].perfil in catalogo()]
    return sum(secao(b.perfil).area * b.comprimento for b in minhas) * PESO_ESPECIFICO + peso([chapas[i] for i in c.criadas.values() if i in chapas])


def nos_lances(edificio, pilar, total: float) -> dict[tuple[str, int], float]:
    """{(planta, ocorrência) do lance: kN}: o que um pilar recebe de `pesos`, repartido pela altura dos lances."""
    from estructo.geometria.solidos import solidos_do_pilar
    lances = solidos_do_pilar(edificio, pilar) if total else []
    altura = sum(p.z1 - p.z0 for p in lances)
    return {(p.pavimento_id, p.ocorrencia): total * (p.z1 - p.z0) / altura for p in lances}


def em_parede(edificio) -> list[tuple[object, float]]:
    """[(macro, kN)] das escadas marinheiro presas numa parede: o peso fica fora do pórtico."""
    from estructo.modelo.conjuntos_metalicos import MARINHEIRO
    macros = [c for c in edificio.conjuntos_metalicos if c.tipo == MARINHEIRO and not c.base]
    barras, chapas = {b.id: b for b in edificio.barras_metalicas}, {c.id: c for c in edificio.chapas_metalicas}
    return [(c, peso_da_macro(c, barras, chapas)) for c in macros]


def _apoios(c, edificio, barras: dict, vigas: dict) -> dict[str, float]:
    """{id: comprimento, m} das vigas e barras que ainda existem embaixo do guarda-corpo."""
    from estructo.modelo.barras_metalicas import FORA_DO_PORTICO
    from estructo.modelo.conjuntos_metalicos import no_piso
    from estructo.modelo.macros_guarda_corpo import ids_dos_apoios
    apoios = {}
    for i in sorted(ids_dos_apoios(c, edificio.conjuntos_metalicos)):
        if i in barras and barras[i].funcao not in FORA_DO_PORTICO:
            apoios[i] = barras[i].comprimento
        elif i in vigas:
            apoios[i] = sum(math.dist(p, q) for p, q in zip(vigas[i].pontos, vigas[i].pontos[1:]))
    return _pelos_montantes(c, barras, vigas, apoios) if apoios and no_piso(c, edificio.conjuntos_metalicos) else apoios


def _pelos_montantes(c, barras: dict, vigas: dict, apoios: dict) -> dict[str, float]:
    """AS.6d: no piso o guarda-corpo ocupa só um pedaço de cada viga: o peso vai pela conta de montantes, cada um na viga em que nasce."""
    from estructo.modelo.macros_guarda_corpo import e_montante
    retas = {i: [(barras[i].inicio, barras[i].fim)] if i in barras else list(zip(vigas[i].pontos, vigas[i].pontos[1:])) for i in apoios}

    def longe(p, a, b) -> float:
        d = (b[0] - a[0], b[1] - a[1])
        k = min(1.0, max(0.0, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2)))
        return math.dist(p[:2], (a[0] + k * d[0], a[1] + k * d[1]))
    saida: dict[str, float] = {}
    for k, i in c.barras.items():
        if e_montante(k) and i in barras:
            perto = min(retas, key=lambda v: (round(min(longe(barras[i].inicio, a, b) for a, b in retas[v]), 3), v))
            saida[perto] = saida.get(perto, 0.0) + 1.0
    return saida or apoios


def soltos(edificio) -> list:
    """As barras de guarda-corpo e de escada marinheiro e as nervuras de piso que não são de macro nenhuma, ou cuja macro perdeu todos os apoios:
    ninguém sabe onde elas pesam."""
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo.conjuntos_metalicos import GUARDA_CORPO, HELICOIDAL, MARINHEIRO, PISO
    if not any(b.funcao in bm.FORA_DO_PORTICO for b in edificio.barras_metalicas):
        return []
    barras, vigas = {b.id: b for b in edificio.barras_metalicas}, {v.id: v for p in edificio.pavimentos for v in p.vigas}
    meus = {i for c in edificio.conjuntos_metalicos if c.tipo == PISO or c.tipo == GUARDA_CORPO and _apoios(c, edificio, barras, vigas) for i in c.barras.values()}
    meus |= {i for c in edificio.conjuntos_metalicos if c.tipo == HELICOIDAL or c.tipo == MARINHEIRO and (not c.base or _fixacoes(c, edificio)) for i in c.barras.values()}
    return [b for b in edificio.barras_metalicas if b.funcao in bm.FORA_DO_PORTICO and b.id not in meus]


def lidas_pelo_calculo(edificio) -> list:
    """O que o cálculo lê das macros de escada, de guarda-corpo e de piso (o travamento da longarina, a força no corrimão, os degraus e o peso das chapas), para
    as assinaturas e os hashes: as macros são desenho nas outras (`processamento.FORA_DA_ASSINATURA`). Vazia no edifício sem elas, que fica com as
    assinaturas já gravadas."""
    from dataclasses import asdict
    from estructo.modelo.conjuntos_metalicos import ESCADA, ESCADA_CENTRAL, ESCADA_LU, GUARDA_CORPO, HELICOIDAL, MARINHEIRO, PISO
    macros = [c for c in getattr(edificio, "conjuntos_metalicos", None) or () if c.tipo in (ESCADA, ESCADA_LU, ESCADA_CENTRAL, GUARDA_CORPO, PISO, MARINHEIRO, HELICOIDAL)]
    if not macros:
        return []
    chapas = {c.id: c for c in edificio.chapas_metalicas}
    return [[c.tipo, c.nome, c.parametros, sorted(c.base), sorted(c.barras.items()),
             [[k, {a: x for a, x in asdict(chapas[i]).items() if a != "revisao"}] for k, i in sorted(c.criadas.items()) if i in chapas]]
            for c in sorted(macros, key=lambda c: c.id)]
