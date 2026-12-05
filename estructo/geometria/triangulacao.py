"""Triangulação de polígono simples com furos, para a malha 3D das extrusões (I.3, ADR-0006).

Método do corte de orelhas ("ear clipping") com pontes até os furos (Eberly, D. "Triangulation by Ear Clipping",
Geometric Tools, 2002–2015): cada furo é ligado ao contorno pelo segmento mais curto que não cruza nenhuma aresta,
o que transforma contorno + furos num único polígono degenerado; depois se cortam orelhas até sobrar um triângulo.
Para V vértices e H furos saem V + 2H − 2 triângulos (cada ponte duplica dois vértices).

Os índices dos triângulos apontam para a lista `contorno + furo 1 + furo 2 + …` (sem vértices repetidos), na ordem
anti-horária vista de cima. O custo é O(V²) por furo e O(V²) no corte, suficiente para plantas de laje.
"""
from __future__ import annotations

from typing import Sequence

from estructo.geometria import poligonos as pg

Ponto = tuple[float, float]
EPS = 1e-12


def _cruz(o: Ponto, a: Ponto, b: Ponto) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _cruzam_propriamente(a: Ponto, b: Ponto, c: Ponto, d: Ponto) -> bool:
    """Os segmentos ab e cd se cruzam num ponto interior aos dois (encostar na ponta não conta)."""
    d1, d2 = _cruz(c, d, a), _cruz(c, d, b)
    d3, d4 = _cruz(a, b, c), _cruz(a, b, d)
    return ((d1 > EPS and d2 < -EPS) or (d1 < -EPS and d2 > EPS)) and \
           ((d3 > EPS and d4 < -EPS) or (d3 < -EPS and d4 > EPS))


def _dentro_do_triangulo(p: Ponto, a: Ponto, b: Ponto, c: Ponto) -> bool:
    """p dentro do triângulo anti-horário abc ou sobre a borda."""
    return _cruz(a, b, p) >= -EPS and _cruz(b, c, p) >= -EPS and _cruz(c, a, p) >= -EPS


def _no_meio(p: Ponto, a: Ponto, b: Ponto) -> bool:
    """p sobre o segmento ab, fora das pontas."""
    if abs(_cruz(a, b, p)) > EPS:
        return False
    t = (p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])
    return EPS < t < (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 - EPS


def _ponte(anel: list[int], furo: list[int], pts: list[Ponto],
           arestas: list[tuple[int, int]]) -> tuple[list[int], tuple[int, int]]:
    """Liga o furo ao anel pelo par (vértice do furo, vértice do anel) mais curto que enxerga sem cruzar arestas e
    que entra no polígono pelo lado de dentro do canto do anel.

    Otimização (04/12/2026, travamento ao abrir o projeto: 3,8 s de 4,2 s da malha 3D estavam aqui): os pares são
    testados do mais curto para o mais longo (empate: a ordem da varredura furo × anel) e o primeiro que passa é o
    escolhido. É o mesmo par que a varredura completa guardava (o menor `d` válido; no empate, o primeiro visto), com
    as mesmas contas, só sem testar os pares mais longos. O teste barato do canto vem antes dos de cruzamento."""
    candidatos = []
    for i in furo:
        a = pts[i]
        for pos, j in enumerate(anel):
            b = pts[j]
            candidatos.append(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2, len(candidatos), i, pos, j))
    candidatos.sort()
    n_anel = len(anel)
    for d, _ordem, i, pos, j in candidatos:
        a, b = pts[i], pts[j]
        ant, prox = pts[anel[pos - 1]], pts[anel[(pos + 1) % n_anel]]
        # o segmento sai de b para dentro do polígono: entre as arestas b→prox e b→ant (canto convexo ou côncavo)
        if _cruz(ant, b, prox) >= 0:           # canto convexo: a precisa ficar dos dois lados internos
            dentro = _cruz(b, prox, a) >= -EPS and _cruz(ant, b, a) >= -EPS
        else:                                   # canto côncavo: basta não estar na fatia externa
            dentro = not (_cruz(b, prox, a) < -EPS and _cruz(ant, b, a) < -EPS)
        if not dentro:
            continue
        if any(_cruzam_propriamente(a, b, pts[u], pts[v]) for u, v in arestas):
            continue
        if any(_no_meio(pts[m], a, b) for m in range(len(pts)) if m not in (i, j)):
            continue                            # a ponte não pode passar por cima de outro vértice
        k = furo.index(i)
        volta = furo[k:] + furo[:k] + [i]
        return anel[:pos + 1] + volta + anel[pos:], (i, anel[pos])
    raise ValueError("furo sem ponte visível até o contorno")


def _aberto(anel: Sequence[Ponto]) -> list[Ponto]:
    """Anel sem o último ponto repetido (contorno "fechado")."""
    pts = [tuple(map(float, p)) for p in anel]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    return pts


def triangular(contorno: Sequence[Ponto], furos: Sequence[Sequence[Ponto]] = ()) -> tuple[list[Ponto], list[tuple[int, int, int]]]:
    """Devolve (pontos, triângulos). `pontos` = contorno + furos, cada um na ordem recebida
    (sem o ponto final repetido de um anel fechado); os triângulos saem
    anti-horários. Supõe contorno simples e furos disjuntos dentro dele (a validação da laje garante, H.1)."""
    externo = _aberto(contorno)
    if len(externo) < 3:
        raise ValueError("contorno com menos de 3 vértices")
    pts: list[Ponto] = list(externo)
    anel = list(range(len(externo)))
    if pg.area_assinada(externo) < 0:
        anel.reverse()
    arestas = [(anel[k], anel[(k + 1) % len(anel)]) for k in range(len(anel))]
    aneis_furos = []
    for f in furos:
        base = len(pts)
        f = _aberto(f)
        pts.extend(f)
        idx = list(range(base, base + len(f)))
        if pg.area_assinada([pts[i] for i in idx]) > 0:
            idx.reverse()                       # furos em sentido horário
        aneis_furos.append(idx)
        arestas += [(idx[k], idx[(k + 1) % len(idx)]) for k in range(len(idx))]
    # furos da direita para a esquerda (a ordem de Eberly; aqui só deixa as pontes curtas)
    for idx in sorted(aneis_furos, key=lambda ix: -max(pts[i][0] for i in ix)):
        anel, ponte = _ponte(anel, idx, pts, arestas)
        arestas.append(ponte)                   # a ponte seguinte não pode cruzar esta
    return pts, _cortar_orelhas(anel, pts)


def _cortar_orelhas(anel: list[int], pts: list[Ponto]) -> list[tuple[int, int, int]]:
    tri: list[tuple[int, int, int]] = []
    lista = list(anel)
    guarda = 0
    while len(lista) > 3:
        n = len(lista)
        cortou = False
        for k in range(n):
            ia, ib, ic = lista[k - 1], lista[k], lista[(k + 1) % n]
            a, b, c = pts[ia], pts[ib], pts[ic]
            if _cruz(a, b, c) <= EPS:
                continue                        # canto côncavo ou plano: não é orelha
            orelha = True
            for m in lista:
                if m in (ia, ib, ic):
                    continue
                p = pts[m]
                if p in (a, b, c):
                    continue
                if _dentro_do_triangulo(p, a, b, c):
                    orelha = False
                    break
            if orelha:
                tri.append((ia, ib, ic))
                del lista[k]
                cortou = True
                break
        if not cortou:
            # sobraram só cantos planos (vértices colineares): remove um deles e segue
            for k in range(len(lista)):
                a, b, c = pts[lista[k - 1]], pts[lista[k]], pts[lista[(k + 1) % len(lista)]]
                if abs(_cruz(a, b, c)) <= EPS:
                    del lista[k]
                    cortou = True
                    break
        guarda += 1
        if not cortou or guarda > 10 * len(anel) + 10:
            raise ValueError("polígono não triangulável (auto-interseção?)")
    if len(lista) == 3 and _cruz(pts[lista[0]], pts[lista[1]], pts[lista[2]]) > EPS:
        tri.append(tuple(lista))
    return tri
