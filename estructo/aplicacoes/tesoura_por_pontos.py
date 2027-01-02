"""MET.44: a tesoura por dois pontos quaisquer do espaço, sem vista de trabalho (pedido do Eng. Rodrigo de 01/01/2027).

O plano dela é o vertical que passa pelos dois apoios. Aqui estão a macro desse plano e os valores que os apoios já dizem; o resto é do painel.
"""
from __future__ import annotations

import math

from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import vistas_trabalho as vt
from estructo.unidades import formatar_numero

VAO_MINIMO = 0.50            # m, em planta: o mesmo que a macro aceita
MESMA_COTA = 0.01            # m


def vao(a, b) -> float:
    return math.dist(a[:2], b[:2])


def plano(a, b) -> vt.VistaTrabalho:
    """O vertical pelos dois apoios, com a horizontal no sentido das vistas prontas, seja qual for a ordem dos cliques."""
    return vt.por_dois_pontos(*((*p, 0.0) for p in vt.da_esquerda(a[:2], b[:2])))


def macro(edificio, a, b, valores: dict) -> cj.ConjuntoMetalico:
    """A tesoura de `a` a `b`. A de uma água sobe do primeiro para o segundo ponto; as outras não dependem da ordem."""
    v = plano(a, b)
    if valores["contorno"] != cj.UMA_AGUA and v.no_plano(a)[0] > v.no_plano(b)[0]:
        a, b = b, a
    return cj.ConjuntoMetalico(cj.proximo_nome(edificio, cj.TESOURA), cj.TESOURA, [tuple(a), tuple(b)], v.u, v.normal, [], dict(valores))


def porticos(edificio, a, b) -> tuple[int, float]:
    """(quantas, afastamento) das tesouras iguais nos pórticos seguidos em que os dois apoios têm pilar."""
    def no_pilar(p) -> bool:
        return any(math.dist(p[:2], (q.x, q.y)) <= cj.PERTO for q in edificio.pilares)
    if not (no_pilar(a) and no_pilar(b)):
        return 1, 0.0
    v = plano(a, b)
    iguais = cj.porticos_paralelos(v, edificio.pilares)
    if iguais is None:
        return 1, 0.0
    quantas, afastamento = iguais
    for r in range(1, quantas):
        if not all(no_pilar([p[k] + r * afastamento * v.normal[k] for k in (0, 1)]) for p in (a, b)):
            return r, afastamento
    return quantas, afastamento


def pelos_apoios(edificio, a, b, valores: dict, escolhidos=frozenset()) -> dict:
    """Os valores do painel com o que os apoios decidem (D-4620): a repetição nos pórticos iguais, só quando os dois estão em pilares, e, em cotas
    diferentes, um telhado que as aceite. `escolhidos`: os que o usuário já mudou à mão para estes apoios; a repetição dele fica."""
    novos = dict(valores)
    if not {"quantidade", "afastamento"} & set(escolhidos):
        quantas, afastamento = porticos(edificio, a, b)
        novos["quantidade"] = quantas
        if quantas > 1:
            novos["afastamento"] = afastamento
    if abs(a[2] - b[2]) > MESMA_COTA and novos["contorno"] not in (cj.UMA_AGUA, cj.PARALELOS):
        novos["contorno"] = cj.PARALELOS
        almas = cj.opcoes(cj.TESOURA, "trelicado", novos)
        if novos["trelicado"] not in almas:
            novos["trelicado"] = almas[0]
    return novos


def previa(edificio, a, b, valores: dict) -> list:
    """As linhas de uma tesoura só, para acompanhar o cursor; vazia onde ela não cabe."""
    if vao(a, b) < VAO_MINIMO:
        return []
    c = macro(edificio, a, b, {**pelos_apoios(edificio, a, b, valores), "quantidade": 1})
    try:
        return [(x.inicio, x.fim) for x in cj.em_retas(cj.gerar(c, edificio.barras_metalicas, **cj.entorno(edificio)).values())]
    except cj.ConjuntoInvalido:
        return []


def texto(a, b) -> str:
    """O que foi marcado, para o alto do painel."""
    medida = f"Apoios marcados: vão de {formatar_numero(vao(a, b), 2)} m"
    if abs(a[2] - b[2]) <= MESMA_COTA:
        return f"{medida}, na cota {formatar_numero(a[2] + 0.0, 2)}."
    return (f"{medida} em planta, da cota {formatar_numero(a[2] + 0.0, 2)} à {formatar_numero(b[2] + 0.0, 2)}. "
            "Com cotas diferentes valem os banzos paralelos, que seguem de um apoio ao outro, e a uma água.")
