"""Separar uma folha em vários detalhes (P.2d, ADR-0007). Sem Qt.

Um DXF do escritório costuma trazer vários detalhes lado a lado numa folha só. A folha importada (um `DetalheTipico`)
se divide em grupos pela proximidade: dois objetos ficam no mesmo grupo quando as caixas deles, cada uma aumentada de
`folga`/2 para cada lado, se tocam; o grupo é o fecho dessa relação (união e busca). Cada grupo vira um detalhe novo,
com a origem no canto de baixo à esquerda da caixa do grupo, a mesma categoria, escala e níveis da folha.

Nome (hipótese D-138): o texto de maior altura do grupo (o título do desenho, no costume do escritório); sem texto,
"<folha> – k" pela ordem. Ordem dos grupos: de cima para baixo e da esquerda para a direita (como se lê a folha),
pela caixa de cada um.
"""
from __future__ import annotations

import copy

from estructo.desenho import detalhes_tipicos as dt

FOLGA_PADRAO = 0.5        # m do objeto: meio metro entre dois detalhes da folha já os separa (a 1:20, 25 mm de papel)
TIPOS_TEXTO = ("Texto", "Título", "Nota")


def _caixa_primitiva(p: dt.Primitiva):
    from estructo.desenho import documento as dd
    return dd.caixa_objeto(dd.ObjetoDesenho(primitiva=p))


def _caixa_anotacao(a):
    xs = [x for x, _ in a.pontos]
    ys = [y for _, y in a.pontos]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _grupos(caixas, folga: float) -> list[list[int]]:
    """Índices agrupados: varredura em x pelas caixas aumentadas e união dos pares que se tocam."""
    pai = list(range(len(caixas)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    h = folga / 2
    grandes = [(c[0] - h, c[1] - h, c[2] + h, c[3] + h) if c is not None else None for c in caixas]
    ordem = sorted((i for i, c in enumerate(grandes) if c is not None), key=lambda i: grandes[i][0])
    abertos: list[int] = []
    for i in ordem:
        ci = grandes[i]
        abertos = [j for j in abertos if grandes[j][2] >= ci[0]]
        for j in abertos:
            cj = grandes[j]
            if cj[1] <= ci[3] and cj[3] >= ci[1]:
                pai[raiz(i)] = raiz(j)
        abertos.append(i)
    por_raiz: dict[int, list[int]] = {}
    for i in range(len(caixas)):
        por_raiz.setdefault(raiz(i), []).append(i)
    return list(por_raiz.values())


def separar(folha: dt.DetalheTipico, folga: float = FOLGA_PADRAO) -> list[dt.DetalheTipico]:
    if not (isinstance(folga, (int, float)) and folga >= 0):
        raise ValueError("a folga entre detalhes deve ser zero ou positiva")
    n_prim = len(folha.primitivas)
    objetos = [*folha.primitivas, *folha.anotacoes]
    caixas = [_caixa_primitiva(p) for p in folha.primitivas] + [_caixa_anotacao(a) for a in folha.anotacoes]
    niveis_obj = folha.nivel_objetos or []
    grupos = []
    for indices in _grupos(caixas, float(folga)):
        cs = [caixas[i] for i in indices if caixas[i] is not None]
        if not cs:
            continue
        caixa = (min(c[0] for c in cs), min(c[1] for c in cs), max(c[2] for c in cs), max(c[3] for c in cs))
        grupos.append((caixa, sorted(indices)))
    grupos.sort(key=lambda g: (-g[0][3], g[0][0]))        # de cima para baixo, da esquerda para a direita
    saida = []
    for k, (caixa, indices) in enumerate(grupos, start=1):
        x0, y0 = caixa[0], caixa[1]
        prims = [copy.deepcopy(objetos[i]) for i in indices if i < n_prim]
        anots = [copy.deepcopy(objetos[i]) for i in indices if i >= n_prim]
        for p in prims:
            p.pontos = [(x - x0, y - y0) for x, y in p.pontos]
        for a in anots:
            a.pontos = [(x - x0, y - y0) for x, y in a.pontos]
            a.id = dt._novo_id()
        textos = [a for a in anots if a.tipo in TIPOS_TEXTO and a.texto.strip()]
        nome = (max(textos, key=lambda a: a.altura_texto).texto.strip().splitlines()[0] if textos
                else f"{folha.nome} – {k}")
        detalhe = dt.DetalheTipico(nome=nome, categoria=folha.categoria, escala=folha.escala,
                                   descricao=f"Separado de {folha.nome}", primitivas=prims, anotacoes=anots)
        if folha.niveis or niveis_obj:
            detalhe.niveis = copy.deepcopy(folha.niveis)
            ordem = [i for i in indices if i < n_prim] + [i for i in indices if i >= n_prim]
            detalhe.nivel_objetos = [niveis_obj[i] for i in ordem] if niveis_obj else []
        saida.append(detalhe)
    return saida
