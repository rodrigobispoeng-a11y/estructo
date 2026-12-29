"""AS.9z3: o comando único de abertura (pedido do Eng. Rodrigo de 29/12/2026). Sem Qt.

Quem marca o vão não escolhe em que ele é: aqui se acha o que está embaixo dele, a parede de fechamento, o piso metálico, a laje de steel deck ou de painéis, ou
a telha da cobertura, e se diz que macro o abre. Na parede marcada num plano paralelo, o vão vai para a linha dela.
"""
from __future__ import annotations

from typing import NamedTuple

from estructo.modelo import aberturas_metalicas as ma
from estructo.modelo import contorno_da_parede as cp
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _escalar, _soma, _unitario

NA_COTA = 0.60               # m: o piso a até isto do plano da vista é o dela
DA_PAREDE = 1.50             # m: idem a parede, que pode ter a telha afastada do eixo dos pilares


class Alvo(NamedTuple):
    tipo: str                                 # a macro que abre o vão: ABERTURA, PISO, VAZAR ou ABRIR
    onde: object                              # a macro em que ele cai
    pontos: list                              # os da macro: o retângulo em volta e, no polígono, os vértices


def da_vista(edificio, vista) -> str:
    """A macro de abertura que mais serve à vista, para o painel antes de marcar."""
    if vista is None or vista.vertical:
        return cj.ABERTURA
    if any(_na_cota(c, z, vista.origem[2]) for c, z in _lajes(edificio)):
        return cj.VAZAR
    return cj.ABRIR if any(c.tipo == cj.TERCAS for c in edificio.conjuntos_metalicos) else cj.ABERTURA


def procurar(edificio, vista, pontos) -> Alvo | None:
    """`pontos`: dois cantos opostos ou os vértices do polígono, no edifício. None se não há nada para abrir ali."""
    marcados = cj.painel_da_vista(vista, *pontos) if len(pontos) == 2 else cp.com_o_contorno(vista, pontos)
    if vista.vertical:
        return _na_parede(edificio, vista, marcados)
    centro = [sum(q[k] for q in marcados[:4]) / 4 for k in range(3)]
    perto = []
    for c in edificio.conjuntos_metalicos:
        if c.tipo == cj.PISO and _dentro(centro, c.pontos[:4]) and _na_cota(c, c.pontos[0][2], centro[2]):
            perto.append((abs(c.pontos[0][2] - centro[2]), cj.PISO, c, c.pontos[0][2]))
    perto += [(abs(z - centro[2]), cj.VAZAR, c, z) for c, z in _lajes(edificio) if _dentro(centro, c.pontos[:4]) and _na_cota(c, z, centro[2])]
    if perto:
        _d, tipo, onde, z = min(perto, key=lambda q: q[0])
        achado = Alvo(tipo, onde, [(q[0], q[1], z) for q in marcados])
    elif (tercas := _tercas(edificio, vista, marcados)) is not None:
        achado = Alvo(cj.ABRIR, tercas, marcados)
    else:
        return None
    if len(marcados) > 4 and achado.tipo != cj.PISO:
        raise ConjuntoInvalido("na cobertura e na laje a abertura é retangular; a poligonal vale nas paredes e no piso metálico")
    return achado


def contornos(edificio, vista) -> list[list]:
    """O contorno de cada vão que a vista mostra, no edifício. O que não se resolve fica de fora: os avisos do modelo dizem por quê."""
    from estructo.modelo import aberturas_cobertura as ac
    from estructo.modelo import aberturas_piso as ap
    saida = []
    for c in edificio.conjuntos_metalicos:
        try:
            if vista.vertical:
                for x in ma.vaos([c]):
                    if abs(_escalar(x.u, vista.normal)) <= 1e-3 and abs(vista.no_plano(x.p)[2]) <= DA_PAREDE:
                        nela = x.contorno or ((0.0, 0.0), (x.largura, 0.0), (x.largura, x.altura), (0.0, x.altura))
                        saida.append([_soma(x.p, (a, x.u), (b, (0.0, 0.0, 1.0))) for a, b in nela])
            elif c.tipo == cj.VAZAR:
                saida += [q for _r, _nome, q in ap.cantos(c) if _na_cota(c, q[0][2], vista.origem[2])]
        except ConjuntoInvalido:
            continue
    # os da cobertura, na planta do último pavimento: a telha está acima dela
    if not vista.vertical and vista.origem[2] >= max((i.cota for i in edificio.instancias()), default=0.0) - NA_COTA:
        saida += [ac.cantos(x) for x in ac.do_edificio(edificio)]
    return saida


def _lajes(edificio) -> list[tuple]:
    """(macro, cota) de cada ocorrência das áreas de steel deck e de painéis deitadas."""
    saida = []
    for c in edificio.conjuntos_metalicos:
        if c.tipo == cj.AREA and len(c.pontos) == 4 and max(q[2] for q in c.pontos) - min(q[2] for q in c.pontos) < 1e-3:
            v = {**cj.padroes(c.tipo), **c.parametros}
            saida += [(c, c.pontos[0][2] + desvio[2]) for _r, desvio in cj._repeticoes(v, (0.0, 0.0, 1.0))]  # noqa: SLF001
    return saida


def _na_cota(_c, z: float, da_vista: float) -> bool:
    return abs(z - da_vista) <= NA_COTA


def _dentro(centro, cantos) -> bool:
    from shapely.geometry import Point, Polygon
    return Polygon([q[:2] for q in cantos]).buffer(1e-6).contains(Point(centro[:2]))


def _tercas(edificio, vista, marcados):
    from estructo.modelo import aberturas_cobertura as ac
    pilares = cj.entorno(edificio)["pilares"]
    tentativa = cj.ConjuntoMetalico("_", cj.ABRIR, marcados[:4], vista.u, vista.normal, [], {})
    for t in edificio.conjuntos_metalicos:
        if t.tipo == cj.TERCAS:
            try:
                if ac.das_tercas([tentativa], t, edificio.barras_metalicas, pilares, edificio.conjuntos_metalicos):
                    return t
            except ConjuntoInvalido:                         # cai nela e não serve: quem lança diz por quê
                return t
    return None


def _na_parede(edificio, vista, marcados) -> Alvo | None:
    """A parede paralela à vista mais perto dela em que o vão cai, com os pontos levados à linha dela."""
    achadas = []
    for c in edificio.conjuntos_metalicos:
        if c.tipo != cj.FECHAMENTO or len(c.pontos) < 4:
            continue
        a, b = c.pontos[:2]
        u = _unitario((b[0] - a[0], b[1] - a[1], 0.0))
        n = (-u[1], u[0], 0.0)
        if abs(_escalar(u, vista.normal)) > 1e-3:
            continue
        for _r, desvio in cj._repeticoes({**cj.padroes(c.tipo), **c.parametros}, c.normal):  # noqa: SLF001
            pe = _soma(a, (1.0, desvio))
            d = _escalar([p - q for p, q in zip(pe, marcados[0])], n)
            if abs(d) > DA_PAREDE:
                continue
            pontos = [_soma(q, (d, n)) for q in marcados]
            if any(ma.na_macro(c, vao) for vao in ma.vaos([cj.ConjuntoMetalico("_", cj.ABERTURA, pontos, vista.u, vista.normal, [], {})])):
                achadas.append((round(abs(d), 4), len(achadas), Alvo(cj.ABERTURA, c, pontos)))
    return min(achadas)[2] if achadas else None
