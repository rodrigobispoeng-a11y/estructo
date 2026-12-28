"""MET.28n: a viga inclinada na chapa de topo ligada à alma de outra viga, com a ponta recortada e as chapas de reforço da alma (D-4371). MET.28s: a que chega ao
pilar, na mesa ou na alma, com chapa de topo ou soldada (D-4376). Sem Qt.

A chapa de topo fica a prumo, encostada no apoio; a viga é cortada a prumo na face dela, ou na do pilar quando é soldada nele, e o resto segue no esquadro da viga: os recortes, o fim
deles e as chapas de reforço. `s` corre no eixo da viga e `v` no esquadro dele, para cima, a contar de onde o eixo encontra a face do apoio. Lá,
x = s·cos θ − v·sen θ e z = s·sen θ + v·cos θ."""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import Ligacao, LigacaoInvalida, Peca
from estructo.aco.ligacao_tipos import X, Y, Parametros
from estructo.geometria.canto_do_recorte import arco, fim_do_recorte

GRAUS = 30.0                                                # além disso o diedro da mesa com a chapa sai da faixa em que o filete vale (AWS D1.1: 60° a 120°)


ONDE = {lt.TOPO: (lt.VIGA, lt.MESA, lt.ALMA), lt.SOLDADA: (lt.MESA, lt.ALMA)}


def limite() -> float:
    return math.tan(math.radians(GRAUS))


def aceita(p: Parametros) -> bool:
    """Se a ligação aceita a viga inclinada."""
    return p.apoio in ONDE.get(p.tipo, ())


def conferir(p: Parametros) -> None:
    """Recusa o que a viga inclinada ainda não aceita, com o motivo."""
    if any(b.sobe for b in (p.pilar, *(d.barra for d in p.diagonais)) if b is not None):
        raise LigacaoInvalida("a inclinação é a da viga que chega: a barra de apoio e as da treliça não a recebem")
    vigas = [b for b in (p.viga, p.outra and p.outra.viga) if b is not None and b.sobe]
    if not vigas:
        return
    if not aceita(p):
        raise LigacaoInvalida("a viga inclinada só se calcula com chapa de topo ou soldada no pilar, com chapa de topo na alma de outra viga ou no joelho e na cumeeira do pórtico")
    if p.contra is not None or p.outra is not None and p.outra.contra is not None:
        raise LigacaoInvalida("a chapa de nó do contraventamento no canto ainda não se calcula com a viga inclinada")
    for b in vigas:
        if b.secao.forma != "I" or b.cone:
            raise LigacaoInvalida(f"a viga «{b.nome}» está inclinada: use um perfil I de altura constante")
        if abs(b.sobe) > limite() + 1e-9:
            raise LigacaoInvalida(f"a viga «{b.nome}» está inclinada mais de {GRAUS:.0f}° ({100 * limite():.0f} %): a solda dela na chapa deixa de ser filete")


# --- as chapas de reforço, as mesmas aqui e na macro do modelo ---------------------------------------------------------------
def nivel(z: float, t: float, tan: float) -> float:
    """O `v` do ponto de altura `z` na face da chapa de topo de espessura `t`; as três na mesma unidade."""
    return (z - t * tan) / math.hypot(1.0, tan)


def contorno_do_reforco(t: float, tan: float, v0: float, v1: float, recortes, passa: float) -> list[tuple[float, float]]:
    """[(x, z)], mm, da face do apoio e do eixo da viga: embaixo na chapa de topo, embaixo na ponta, em cima na ponta e em cima na chapa de topo. As bordas `v0` e `v1`
    são paralelas à viga, a da chapa de topo fica a prumo e a ponta, no esquadro da viga, passa ao menos `passa` do fim do recorte mais longo; `recortes`: o
    `s` do fim de cada um. A borda mais comprida sai de 5 em 5 mm."""
    k = math.hypot(1.0, tan)
    sen, cos = tan / k, 1 / k
    comeca = [(t + v * sen) / cos for v in (v0, v1)]
    fim = min(comeca) + 5 * math.ceil((max(recortes) + passa - min(comeca)) / 5 - 1e-9)
    return [(s * cos - v * sen, s * sen + v * cos) for s, v in ((comeca[0], v0), (fim, v0), (fim, v1), (comeca[1], v1))]


def fins(h: float, tan: float, cima: float, baixo: float, ate: float) -> tuple[float, float]:
    """mm: o `s` em que acabam o recorte de cima e o de baixo da viga de altura `h`; 0 no lado sem recorte."""
    k = math.hypot(1.0, tan)
    return tuple(fim_do_recorte(ate, tan, v0, v1) * k if q else 0.0 for q, v0, v1 in ((cima, h / 2 - cima, h / 2), (baixo, -h / 2, baixo - h / 2)))


# --- na calculadora ----------------------------------------------------------------------------------------------------------
def altura_do_reforco(p: Parametros) -> tuple[float, float]:
    """(v de baixo, v de cima), em m, das chapas na alma."""
    s = p.viga.secao
    (_, ts), (_, ti) = lt._mesas(s)
    raio = lt._ate_a_parte_reta(s)
    alma = -s.h / 2 + (p.recorte_baixo / 1000 or ti + raio), s.h / 2 - (p.recorte_cima / 1000 or ts + raio)
    chapa = (nivel(z, p.t_chapa / 1000, p.viga.sobe) for z in lt._altura_da_chapa(p))
    r = lt.faixa_do_reforco(*(1000 * q for q in (*alma, *chapa)), p.solda_alma * 2 ** 0.5)
    return r[0] / 1000, r[1] / 1000


def cantos_do_reforco(p: Parametros, baixo: float, cima: float) -> list[tuple[float, float]]:
    acaba = fins(1000 * p.viga.secao.h, p.viga.sobe, p.recorte_cima, p.recorte_baixo, p.recorte_comprimento)
    return [(x / 1000, z / 1000) for x, z in contorno_do_reforco(p.t_chapa, p.viga.sobe, 1000 * baixo, 1000 * cima, acaba, p.reforco_comprimento)]


def ponta(p: Parametros, g: Ligacao, x0: float, face: float) -> None:
    """A viga cortada a prumo em `x0`, na chapa de topo ou na face do pilar, até uma altura e meia depois do recorte, cortada ali no esquadro dela. Os esforços são nos eixos da viga, onde o eixo dela cruza a
    face do apoio ou, com `distancia`, essa abscissa."""
    b, s, nome = p.viga, p.viga.secao, p.viga.nome
    k = math.hypot(1.0, b.sobe)
    u, n, t = np.array([1.0, 0.0, b.sobe]) / k, np.array([-b.sobe, 0.0, 1.0]) / k, x0 - face
    (bs, ts), (bi, ti) = lt._mesas(s)
    no = lambda q, v: face * X + q * u + v * n  # noqa: E731
    comeca = lambda v: t * k + v * b.sobe  # noqa: E731
    vs, vi = (s.h - ts) / 2, (ti - s.h) / 2
    em_cima, embaixo = (p.recorte_cima, p.recorte_baixo) if p.apoio == lt.VIGA else (0.0, 0.0)
    recortes = [(1, em_cima / 1000, vs), (-1, embaixo / 1000, vi)]
    if p.apoio == lt.VIGA:
        lt.conferir_o_recorte(p, s.h, p.recorte_comprimento / 1000 - t)
    acaba = [q / 1000 for q in fins(1000 * s.h, b.sobe, em_cima, embaixo, p.recorte_comprimento)]
    fim = max(comeca(vs), comeca(vi)) + max(acaba) + max(1.1 * s.h, 0.25, p.reforco_comprimento / 1000 + s.h / 2 if p.reforco > 0 else 0.0)
    lados, mesas = [], []
    for (sinal, corte, meio), ate, larg, esp, onde in zip(recortes, acaba, (bs, bi), (ts, ti), ("mesa superior", "mesa inferior")):
        de = ate if corte else comeca(meio)
        mesas.append(Peca(f"{nome} {onde}", [lt._faixa(no(de, meio), no(fim, meio), q * larg / 2 * Y) for q in (1, -1)], esp, b.aco, lm.PERFIL, nome))
        borda = sinal * (s.h / 2 - corte)
        canto = [(comeca(borda), borda), *(arco(ate, borda, 1, sinal, p.recorte_raio / 1000) if p.recorte_raio else [(ate, borda)])] if corte else []
        lados.append([*canto, (de, meio), (fim, meio)])
    em_cima, embaixo = lados
    g.pecas += [*mesas, Peca(f"{nome} alma", [np.array([no(*q) for q in (*embaixo, *em_cima[::-1])])], s.tw, b.aco, lm.PERFIL, nome)]
    centro, longe = lt._no_centroide(s) * n, 0.0 if p.distancia is None else (p.distancia / 1000 - face) * k
    g.extremos.append(lm.Extremo(nome, no(fim, 0.0) + centro, np.array([u, Y, n]), aplicacao=no(longe, 0.0) + centro, esforcos=dict(p.casos),
                                segue=lt.segura_o_empenamento(p.tipo, s)))
