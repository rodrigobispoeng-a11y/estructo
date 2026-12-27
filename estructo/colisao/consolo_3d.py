"""P.12e1d (pedido do Eng. Rodrigo, 24/12/2026): as barras do consolo calculado no visualizador «Ferros em 3D». Sem Qt.

Eixos (m): x da face do pilar para a ponta, y na largura (0 no meio), z da base do consolo para cima. As posições N1, N2...
são as do detalhe (`aplicacoes.consolo_desenho.itens`), com as mesmas quantidades. O encaixe entre as peças é o da montagem:
a costura por fora, os estribos por dentro dela e em volta do tirante, e as construtivas ao lado das barras de fora.

O tirante fica na altura útil do cálculo, também quando desce para passar sob o do consolo vizinho (D-3627), e o estribo passa por
cima dele. No pré-moldado o cálculo já conta com isso, e o estribo fica no cobrimento (D-3700). Na calculadora o cobrimento é o do
tirante: o do estribo é ele menos a bitola (D-2253).

O pilar entra com a largura do consolo e sem armadura, que a calculadora não conhece."""
from __future__ import annotations

import math

from estructo.aplicacoes import consolo_desenho as cd
from estructo.colisao import barra3d as b3
from estructo.colisao import cena as cn
from estructo.colisao import hospedeiro as hp
from estructo.concreto.pino_consolo import PERNA
from estructo.desenho.barra import pino_minimo

PILAR_ACIMA = 0.50                     # m de pilar mostrados acima do consolo
FOLGA_PE = 0.15                        # m de pilar abaixo da ponta do tirante
AJUSTE_MAX, PASSO = 0.05, 0.001         # m, o maior ajuste de montagem de um estribo e o passo da procura
AMARRADAS = (("tirante", "solda"), ("tirante", "costura"), ("tirante", "estribo"), ("costura", "estribo"),       # ou soldadas umas nas outras
             ("construtiva", "tirante"), ("construtiva", "solda"), ("construtiva", "costura"), ("construtiva", "estribo"))
COR_ELASTOMERO, COR_CHAPA = (0.16, 0.17, 0.19), (0.62, 0.66, 0.70)
OPACIDADE_ELASTOMERO = 0.55            # na fretada, para as chapas aparecerem


def _livre(x: float, obstaculos) -> float:
    """O lugar mais perto de `x` em que o estribo não toca os `obstaculos` (posição, folga antes e folga depois dela), a no
    máximo AJUSTE_MAX; sem lugar, `x` (o ajuste de montagem da D-783)."""
    for k in range(int(round(AJUSTE_MAX / PASSO)) + 1):
        for v in (x - k * PASSO, x + k * PASSO):
            if all(o - v >= antes or v - o >= depois for o, antes, depois in obstaculos):
                return v
    return x


def _no_canto(phi_laco: float, phi: float, dy: float) -> float:
    """Distância (m), entre eixos, do ramo do laço à barra que passa por dentro do canto dele, a `dy` do ramo do lado: o
    encosto no ramo reto ou, dentro da curva, o que a barra precisa para caber nela."""
    pino = pino_minimo(phi_laco, "50A", "estribo") / 1000.0
    raio, dentro = (pino + phi_laco / 1000.0) / 2, (pino - phi / 1000.0) / 2 - 2 * PASSO
    encosto, falta = (phi_laco + phi) / 2000.0 + PASSO, raio - dy
    if falta <= 0 or dentro <= falta:
        return encosto if falta <= 0 else max(encosto, raio)
    return max(encosto, raio - math.sqrt(dentro ** 2 - falta ** 2))


def _prisma(nome: str, contorno, larg: float, cobrimento: float, papel: str = "") -> hp.Prisma:
    """Contorno (x, z) extrudado na largura."""
    return hp.Prisma(nome, tuple(contorno), larg, origem=(0.0, larg / 2, 0.0), eixo_u=(1.0, 0.0, 0.0), eixo_v=(0.0, 0.0, 1.0),
                     cobrimento=cobrimento, papel=papel)


def _caixa(nome: str, x: tuple, y: float, z: tuple, cor, opacidade: float):
    """Paralelepípedo só de vista; `y` é a largura."""
    p = _prisma(nome, ((x[0], z[0]), (x[1], z[0]), (x[1], z[1]), (x[0], z[1])), y, 0.0)
    return cn._solido(nome, "almofada", "almofada", cn.malha_hospedeiro(p), cor, opacidade)


def almofada(r) -> list:
    """A almofada sobre o consolo; na fretada, o elastômero translúcido com as chapas por dentro."""
    d, p = r.dados, r.dados.almofada
    if p is None:
        return []
    x0, x1, z0 = d.a - p.a / 2, d.a + p.a / 2, d.h
    pecas = [_caixa("almofada:elastomero", (x0, x1), p.b, (z0, z0 + p.altura), COR_ELASTOMERO,
                    OPACIDADE_ELASTOMERO if p.fretada else 1.0)]
    for k in range(p.camadas + 1 if p.fretada else 0):
        z = z0 + p.cob_v + k * (p.h + p.chapa)
        pecas.append(_caixa(f"almofada:chapa{k + 1}", (x0 + p.cob_l, x1 - p.cob_l), p.b - 2 * p.cob_l, (z, z + p.chapa),
                            COR_CHAPA, 1.0))
    return pecas


def barras_consolo(r) -> tuple[list, list, set]:
    """Barras 3D, hospedeiros e contatos esperados do `concreto.consolo.ResultadoConsolo`. Com o consolo da face oposta (D-3702), o tirante e a
    costura saem inteiros, e as outras peças, só as deste lado."""
    d, c, nome = r.dados, r.dados.cobrimento, r.dados.nome
    f, fc, ft, fk = (v / 1000.0 for v in (r.phi, r.phi_cost, r.phi_transv, cd.PHI_CONSTRUTIVA))
    tang, cos = r._inclinacao
    meia = d.b / 2 - c                                           # do meio à face de fora da costura
    itens = list(enumerate(cd.itens(r), 1))
    barras: list[b3.Barra3D] = []
    grupos: dict[str, list[str]] = {}

    def barra(peca: str, marca: int, pontos, phi: float, fechada: bool = False) -> None:
        ids = grupos.setdefault(peca, [])
        ids.append(f"N{marca}#{peca}{len(ids) + 1}")
        estribo = peca in ("costura", "estribo")
        barras.append(b3.Barra3D(ids[-1], tuple(pontos), bitola=phi, uso="estribo" if estribo else "longitudinal",
                                 fechada=fechada, papel="estribo" if estribo else "longitudinal", marca=marca, elemento=nome,
                                 so_choque=peca == "pino"))       # ele sai do consolo para entrar na viga

    def marcas(peca: str) -> list[int]:
        """A posição de cada peça, na ordem em que o detalhe as conta."""
        deste_lado = 2 if d.oposto and peca == "estribo" else 1
        return [n for n, i in itens if i.peca == peca for _ in range(i.n // deste_lado)]

    # tirante: na altura útil, com a dobra no pilar por dentro do ramo de trás da costura
    z = r.d
    canto = max(0.0, pino_minimo(r.phi_transv, "50A", "estribo") / 2000.0 - f / 2)      # a barra encosta na curva do estribo
    fora = meia - fc - ft - f / 2 - canto
    tir = itens[0][1]
    pe = z + f / 2 - (0.0 if d.oposto else tir.medidas[1] / 100.0)
    x_dobra = c - d.pilar + fc / 2 + _no_canto(r.phi_cost, r.phi, meia - fc / 2 - fora)
    for k in range(r.n):
        y = -fora + 2 * fora * k / (r.n - 1)
        if d.pino is not None and abs(y) < 1e-9:                 # a barra do meio dá passagem ao pino
            y = (r.phi + d.pino.phi) / 2000.0 + PASSO
        de_tras = ((c - d.pilar - d.comprimento, y, z),) if d.oposto else ((x_dobra, y, pe), (x_dobra, y, z))
        barra("tirante", 1, (*de_tras, (d.comprimento - c, y, z)), r.phi)
    # a barra soldada por baixo da ponta do tirante
    x_solda = d.comprimento - c - f / 2
    barra("solda", 2, ((x_solda, -meia, z - f), (x_solda, meia, z - f)), r.phi)
    # laços da costura, por fora de tudo; o primeiro desce se encostar na barra soldada
    q, fins = meia - fc / 2, []
    for marca, alt in zip(marcas("costura"), r.y_costura):
        alt = min(alt, z - 1.5 * f - fc / 2 - PASSO)
        fim = d.comprimento - c - fc / 2
        if tang > 0:
            fim = min(fim, (alt - (c + fc / 2) / cos) / tang)
        fins.append(fim)
        tras = -d.pilar - fim if d.oposto else c + fc / 2 - d.pilar
        barra("costura", marca, ((tras, -q, alt), (fim, -q, alt), (fim, q, alt), (tras, q, alt)), r.phi_cost, True)
    # estribos verticais, por dentro da costura e por cima do tirante
    q, topo = meia - fc - ft / 2, max(z + f / 2, d.h - c - ft) + ft / 2     # no cobrimento, quando o tirante deixa
    curva = (pino_minimo(r.phi_cost, "50A", "estribo") + r.phi_cost) / 2000.0
    if tang > 0:                                              # nem o canto de baixo do estribo encosta no laço
        curva = max(curva, (pino_minimo(r.phi_transv, "50A", "estribo") + r.phi_transv) / 2000.0 / tang)
    ao_lado = (d.pino.phi + r.phi_transv) / 2000.0 + PASSO if d.pino is not None else 0.0
    no_pino = [(d.pino.x, ao_lado, ao_lado)] if d.pino is not None else []
    for marca, x in zip(marcas("estribo"), r.x_estribos):
        frente = [(fim, curva + 3 * PASSO, (fc + ft) / 2 + PASSO) for fim in fins]
        x = _livre(x, [*frente, *no_pino, (x_solda, (f + ft) / 2 + PASSO, (f + ft) / 2 + PASSO)])
        baixo = tang * x + (c + ft / 2) / cos
        barra("estribo", marca, ((x, -q, baixo), (x, q, baixo), (x, q, topo), (x, -q, topo)), r.phi_transv, True)
    # construtivas: por dentro dos laços e dos estribos, ao lado das barras de fora do tirante
    recuo = c + max(fc, ft) + fk / 2 + PASSO
    q = fora - f / 2 - fk / 2
    x1 = d.comprimento - c - max(fc / 2 + _no_canto(r.phi_cost, cd.PHI_CONSTRUTIVA, meia - fc / 2 - q), f + fk / 2)
    (xa, _za), (xb, _zb), _ = cd.construtiva(r)
    x0 = x1 - (xb - xa)

    def na_misula(x: float) -> float:
        return tang * x + recuo / cos
    marca, = {n for n, i in itens if i.peca == "construtiva"}
    for y in (-q, q):
        barra("construtiva", marca, ((x0, y, na_misula(x0)), (x1, y, na_misula(x1)), (x1, y, d.h - c)), cd.PHI_CONSTRUTIVA)

    if d.pino is not None:
        xp, dobra = d.pino.x, d.h - cd.embutimento(r) + d.pino.phi / 2000.0
        barra("pino", itens[-1][0], ((xp - PERNA, 0.0, dobra), (xp, 0.0, dobra), (xp, 0.0, d.h + d.pino.altura)), d.pino.phi)

    base = min(pe - FOLGA_PE, x0 * tang - 0.1, -0.5 * d.h)
    hosp = [_prisma(f"{nome}-pilar", ((-d.pilar, base), (0.0, base), (0.0, d.h + PILAR_ACIMA), (-d.pilar, d.h + PILAR_ACIMA)),
                    d.b, c, "pilar"),
            _prisma(nome, ((0.0, 0.0), (d.comprimento, d.h_misula), (d.comprimento, d.h), (0.0, d.h)), d.b, c)]
    contatos = {frozenset((i, j)) for a, b_ in AMARRADAS for i in grupos[a] for j in grupos[b_]}
    return barras, hosp, contatos


# --- o detalhe do consolo do edifício (PRE.13o) ------------------------------------------------------------------------------
def dados(r) -> dict:
    """O que o detalhe guarda para «Ferros em 3D», em tipos simples. Com o consolo da face oposta (D-3702), as peças dele também, espelhadas."""
    barras, hosp, contatos = barras_consolo(r)
    lista = [[b.id, b.marca, float(b.bitola), b.uso, b.fechada, b.papel, b.so_choque, [[float(v) for v in p] for p in b.pontos]] for b in barras]
    concreto = [[h.id, [[float(v) for v in p] for p in h.contorno], float(h.comprimento), float(h.cobrimento), h.papel] for h in hosp]
    pares = sorted(sorted(c) for c in contatos)
    if r.dados.oposto:
        inteiras = {b.id for b in barras if b.id.split("#")[1].startswith(("tirante", "costura"))}
        meio = -r.dados.pilar / 2.0
        lista += [[f"{i}'", *campos, [[2 * meio - x, y, z] for x, y, z in pontos]] for i, *campos, pontos in lista if i not in inteiras]
        pares += [[i if i in inteiras else f"{i}'" for i in par] for par in pares if not set(par) <= inteiras]
        nome, contorno, *resto = concreto[-1]
        concreto.append([f"{nome} (oposto)", [[2 * meio - x, z] for x, z in reversed(contorno)], *resto])
    return {"nome": r.dados.nome, "barras": lista, "concreto": concreto, "contatos": pares}


def colocar(d: dict) -> tuple[list, list, set]:
    """(barras, concreto, contatos esperados) do que `dados` guardou."""
    barras = [b3.Barra3D(i, tuple(map(tuple, pontos)), bitola=phi, uso=uso, fechada=fechada, papel=papel, marca=marca, elemento=d["nome"], so_choque=so_choque)
              for i, marca, phi, uso, fechada, papel, so_choque, pontos in d["barras"]]
    return barras, [_prisma(nome, map(tuple, contorno), *resto) for nome, contorno, *resto in d["concreto"]], {frozenset(c) for c in d["contatos"]}
