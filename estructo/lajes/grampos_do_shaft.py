"""CT.10 (D-2549): o arranjo simplificado dos estribos junto dos shafts da laje treliçada. Sem Qt; kN, m.

Pedido do Eng. Rodrigo de 24/12/2026: «esses ferros cruzando um com o outro não são exequíveis». Duas regras:
- um grampo só: 1 ramo, uma bitola e um espaçamento; a peça larga leva linhas dele, uma em cada barra de baixo;
- no cruzamento de duas faixas só a nervura transversal que já tem trecho com V > VRd1 leva grampos. Um ramo vertical serve às duas direções, desde que resista à
  resultante dos cortantes por metro, v = raiz(vx² + vy²) (fib Model Code 2010, 7.3.5; EN 1992-2, anexo LL): na largura b da
  nervura, V = raiz(Vy² + (Vx·b/bx)²), no d dela, o do grampo; a favor da segurança com os dois máximos no mesmo ponto e na mesma combinação.
A tira ou a vigota só leva grampos no que sobra do trecho dela fora dos cruzamentos.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.lajes import nervurada as nv

BITOLA = 8.0                        # mm: com ø 6.3 os cruzamentos pedem c/5 (285 grampos em 2 espaçamentos contra 208 em 1, D-2549)
BASE_CM = 4                         # o lado de baixo do grampo que cabe na nervura de 9 cm: o mesmo em todas as peças
ESPACAMENTO, APERTADO = 0.10, 0.05  # m: o de todos os grampos e o de onde ele não basta e não há barra para outra linha
JUNTAR = 0.30                       # m: trechos da mesma peça a menos disto são um jogo só
DUAS_LINHAS = 0.11                  # m: a peça mais larga leva pelo menos duas linhas (o TQS, 2 ramos: D-2548)
DA_FACE = 0.05                      # m: do primeiro grampo da tira ou da vigota à face da nervura transversal
ENTRE_LINHAS = 0.04                 # m: a base de um grampo
MEIO = 1e-3


@dataclass(frozen=True)
class Transversal:
    """O retângulo de uma nervura transversal que pode levar os grampos do cruzamento: de `t0` a `t1` na largura, `u0` a `u1` ao longo."""
    t0: float
    t1: float
    u0: float
    u1: float


@dataclass(frozen=True)
class Cruzamento:
    """O trecho com V > VRd1 de uma tira ou vigota dentro de uma transversal, com o cortante dela por metro de largura."""
    de: float                       # na largura da transversal
    ate: float
    u0: float                       # ao longo da transversal: a largura da tira ou vigota
    u1: float
    por_metro: float                # kN/m: V/b


def espacamento(d: float, norma: bool) -> float:
    """m: o dos grampos; pelo critério da norma, também o smáx de 0,6·d (18.3.3.2)."""
    return min(ESPACAMENTO, math.floor(60.0 * d + 1e-6) / 100.0) if norma else ESPACAMENTO


def linhas_que_cabem(b: float, cobrimento: float) -> int:
    """Quantas linhas de grampos cabem na largura `b`, a `ENTRE_LINHAS` uma da outra."""
    return 1 + max(0, math.floor((b - 2 * cobrimento) / ENTRE_LINHAS + 1e-6))


def separar(coord: float, b: float, zonas: list, limites: tuple, transversais: list, s: float) -> tuple[list, list]:
    """([(de, até, V, livre0, livre1)], [Cruzamento]) da tira ou vigota: o que fica fora das transversais, com o espaço livre em
    que cabem os grampos, e o que passa para elas. A ponta de até s/2 do trecho que segue dentro da transversal é dos grampos dela."""
    c0, c1 = coord - b / 2, coord + b / 2
    nos = sorted((t.t0, t.t1) for t in transversais
                 if min(c1, t.u1) - max(c0, t.u0) >= b / 2 - MEIO and max(t.u0 - c0, c1 - t.u1, 0.0) <= APERTADO + MEIO)
    cruzamentos = [Cruzamento(a, z, c0, c1, v / b) for a, z in nos for de, ate, v in zonas if min(z, ate) - max(a, de) > MEIO]
    vaos, u = [], limites[0]
    for a, z in nos:
        if z <= limites[0] or a >= limites[1]:
            continue
        if a - u > MEIO:
            vaos.append((u, a, u > limites[0] + MEIO, True))
        u = max(u, z)
    if limites[1] - u > MEIO:
        vaos.append((u, limites[1], u > limites[0] + MEIO, False))
    fora = []
    for a, z, no_a, no_z in vaos:
        for de, ate, v in zonas:
            i, f = max(a, de), min(z, ate)
            encosta = no_a and de < a - MEIO or no_z and ate > z + MEIO        # o trecho segue dentro da transversal
            if f - i > (s / 2 if encosta else 0.0) + MEIO:
                fora.append((i, f, v, a + (DA_FACE if no_a else 0.0), z - (DA_FACE if no_z else 0.0)))
    return fora, cruzamentos


def somar_cruzamentos(t0: float, t1: float, b: float, zonas: list, perfil: list, limites: tuple, cruzamentos: list) -> list:
    """Os trechos da transversal com os dos cruzamentos dela, cada um com a resultante dos dois cortantes."""
    saida = list(zonas)
    for c in cruzamentos:
        if min(c.ate, t1) - max(c.de, t0) <= MEIO:
            continue
        u0, u1 = max(c.u0, limites[0]), min(c.u1, limites[1])
        if u1 - u0 <= MEIO:
            continue
        us = [u for u, _v in perfil if u0 < u < u1]
        aqui = max((v for u, v in perfil if u0 - MEIO <= u <= u1 + MEIO), default=0.0)
        # a barra que atravessa a largura da tira sem estação dentro dela: as duas estações vizinhas
        antes = max((q for q in perfil if q[0] <= u0), default=None, key=lambda q: q[0])
        depois = min((q for q in perfil if q[0] >= u1), default=None, key=lambda q: q[0])
        if not us:
            aqui = max(aqui, *(q[1] for q in (antes, depois) if q is not None), 0.0)
        saida.append((u0, u1, math.hypot(aqui, c.por_metro * b)))
    return saida


def juntar(zonas: list, junta: float) -> list:
    """Os trechos (de, até, V, livre0, livre1) da mesma peça a menos de `junta` viram um, com o maior V; só no mesmo espaço livre."""
    saida: list = []
    for z in sorted(zonas):
        a = saida[-1] if saida else None
        if a is not None and a[3:] == z[3:] and z[0] - a[1] < junta:
            saida[-1] = (a[0], max(a[1], z[1]), max(a[2], z[2]), *a[3:])
        else:
            saida.append(z)
    return saida


def _grampo(v: float, b: float, h: float, d: float, vrd1: float, barras: int, par, s: float, norma: bool):
    """O estribo do jogo: a menor quantidade de linhas, uma por barra de baixo, que baste a cada `s`; senão, a cada 5 cm."""
    sec = nv.SecaoNervura("x", b, b, h, h / 2, b, b, h)
    linhas = 2 if b > DUAS_LINHAS and barras >= 2 else 1

    def com(n, passo):
        e = nv.dimensionar_estribos(v, sec, d, par.fck, par.cobrimento, 1, (BITOLA,), 0.0, vrd1, linhas=n, na_faixa=True)
        e.avisos, e.s, e.base_cm = [], passo, min(e.base_cm, BASE_CM)
        return e
    if norma:                       # a distância entre ramos da 18.3.3.2
        entre = nv.espacamento_dos_ramos(v, com(1, s).vrd2, d)
        livre = b - 2 * par.cobrimento - BITOLA / 1000.0
        linhas = max(linhas, min(barras, 1 if barras < 2 else math.ceil(livre / entre - 1e-9) + 1 if livre > entre else 1))
    for passo in (s, APERTADO):
        for n in range(linhas, max(linhas, min(barras, linhas_que_cabem(b, par.cobrimento))) + 1):
            e = com(n, passo)
            if e.ok:
                return e
    e.avisos.append(f"VSd = {v:.2f} kN: os grampos não bastam (17.4.2.2)")
    return e


def armar(direcao: str, coord: float, b: float, h: float, d: float, vrd1: float, barras: int, zonas: list, par,
          norma: bool) -> tuple[list, list]:
    """([FaixaEstribos], avisos): um jogo por trecho (de, até, V, livre0, livre1), com teto(L/s) grampos centrados nele e
    dentro do espaço livre."""
    s = espacamento(d, norma)
    saida, avisos = [], []
    for de, ate, v, livre0, livre1 in juntar(zonas, JUNTAR):
        e = _grampo(v, b, h, d, vrd1, barras, par, s, norma)
        n = e.pecas = max(1, math.ceil((ate - de) / e.s - 1e-3))
        if (n - 1) * e.s > livre1 - livre0 + 1e-9:
            n = e.pecas = max(1, math.floor((livre1 - livre0) / e.s + 1e-6) + 1)
        vao = (n - 1) * e.s
        primeiro = max(min((de + ate - vao) / 2, livre1 - vao), livre0) if livre1 > livre0 else (livre0 + livre1) / 2
        e.inicio, e.fim = primeiro - e.s / 2, primeiro + vao + e.s / 2
        e.afastado, e.como_tqs, e.simples = True, not norma, True
        saida.append(nv.FaixaEstribos(direcao, "a", [coord], e, b))
        avisos += e.avisos
    return saida, avisos


def cruzados(faixas: list, cobrimento: float) -> list[tuple]:
    """Os pares de jogos em direções diferentes com um grampo que toca ou atravessa um do outro na planta."""
    def retangulo(f):
        e, c, meia = f.estribo, f.coords[0], f.faixa / 2 - cobrimento
        u0, u1 = sorted((e.inicio, e.fim))
        us = (u0 + e.s / 2, u1 - e.s / 2)
        return (us, (c - meia, c + meia)) if f.direcao == "x" else ((c - meia, c + meia), us)
    saida = []
    for i, f in enumerate(faixas):
        for g in faixas[i + 1:]:
            if f.direcao != g.direcao and all(min(p[1], q[1]) - max(p[0], q[0]) > -MEIO for p, q in zip(retangulo(f), retangulo(g))):
                saida.append((f, g))
    return saida
