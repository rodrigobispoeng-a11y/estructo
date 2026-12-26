"""MET.37: onde passam os eixos dos apoios da viga, para a folha dela dizer a folga de cada ponta e a distância de eixo a eixo. Sem Qt.

A forma é a do manual «Desenho de Estruturas Metálicas» (CBS SENAI, 1979, parte 1, páginas 281 e 282): junto do comprimento da viga, o que vai
de cada ponta dela ao eixo do apoio e, na outra linha, de eixo a eixo.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import fabricacao as fb
from estructo.modelo import perfis_metalicos as pf

ATE, DE_LADO, DENTRO = 700.0, 60.0, 5.0          # mm: o eixo do apoio fica até aqui além da ponta; o quanto ele sai do eixo da viga; o quanto a ponta passa dele


def _tem_eixo(q) -> bool:
    """O conjunto de um perfil só: o calculado aqui ou o soldado pelo editor (`pecas_exatas.Exata`); a treliça e o pilar treliçado não têm."""
    return hasattr(q, "acabado") and hasattr(q, "origem") and getattr(q, "perfil", None) in pf.catalogo()


def _reta(q) -> tuple[np.ndarray, np.ndarray]:
    o, es = np.array(q.origem[0], float), np.array(q.origem[1], float)
    a, b = q.acabado
    return o + a * es, o + b * es


def _cruza(p: np.ndarray, e: np.ndarray, viga, q) -> float | None:
    """O s (desde p, ao longo de e) em que o eixo do apoio `q` cruza o da viga; None: não cruza nela."""
    a, b = _reta(q)
    d = b - a
    altura = pf.perfil(viga.perfil).h / 2
    if q.elemento == fb.PILAR:
        s = float((a - p) @ e)
        alto = p + s * e
        lado = float(np.linalg.norm((a - alto)[:2]))
        z0, z1 = sorted((a[2], b[2]))
        return s if lado <= DE_LADO and abs(e[2]) < 0.99 and z0 - altura <= alto[2] <= z1 + altura else None
    g = np.array([-d[1], d[0]])                                   # a normal do apoio em planta
    k = float(e[:2] @ g)
    if np.linalg.norm(d[:2]) < 1.0 or abs(k) < 0.2 * float(np.linalg.norm(g)):       # quase paralelas
        return None
    s = float((a - p)[:2] @ g) / k
    x = p + s * e
    t = float((x - a)[:2] @ d[:2]) / float(d[:2] @ d[:2])
    if not -0.02 <= t <= 1.02:
        return None
    return s if abs(float(x[2] - (a + t * d)[2])) <= altura + pf.perfil(q.perfil).h / 2 + 1.0 else None


def folgas(f: fb.Fabricacao, viga) -> tuple[float, float] | None:
    """mm de cada ponta do comprimento acabado ao eixo do apoio dela; None: uma das pontas não chega num pilar nem numa viga."""
    if viga.elemento != fb.VIGA or not _tem_eixo(viga):
        return None
    a, b = _reta(viga)
    L = float(np.linalg.norm(b - a))
    e = (b - a) / L
    antes, depois = [], []
    for m in (*f.pilares, *f.vigas):
        for q in m.pecas:
            if q is viga or not _tem_eixo(q) or (s := _cruza(a, e, viga, q)) is None:
                continue
            if -ATE <= s <= DENTRO:
                antes.append(-s)
            elif L - DENTRO <= s <= L + ATE:
                depois.append(s - L)
    return (min(antes), min(depois)) if antes and depois else None


def folgas_da_marca(f: fb.Fabricacao, marca) -> tuple[float, float] | None:
    """As da viga desenhada, se todas as da marca, montadas num sentido ou no outro, têm as mesmas."""
    minhas = folgas(f, marca.peca)
    if minhas is None:
        return None
    for q in marca.pecas:
        dela = folgas(f, q)
        if dela is None or not any(max(abs(i - j) for i, j in zip(v, minhas)) <= 0.6 for v in (dela, dela[::-1])):
            return None
    return minhas


PT_ATE = 1200.0                                  # mm: mais longe do que isto, o ponto de trabalho é o da outra metade da barra emendada


def pts_da_marca(f: fb.Fabricacao, marca) -> tuple[tuple[float, float], tuple[float, float] | None] | None:
    """MET.37, da barra solta (contraventamento): (mm de cada ponta dela ao ponto de trabalho, os catetos da inclinação de PT a PT), iguais em todas
    as da marca; None: alguma vai de eixo a eixo ou não tem a mesma medida. Os catetos: na parede, a horizontal e a altura; na cobertura, a
    medida ao longo do eixo mais próximo e a outra no plano dela; None: a barra não dá nenhum dos dois casos."""
    iguais = []
    for q in marca.pecas:
        if not _tem_eixo(q) or q.elemento != fb.BARRA or getattr(q, "eixo_a_eixo", True) or q.elemento_id not in f.pontos:
            return None
        a, b = _reta(q)
        e = (b - a) / np.linalg.norm(b - a)
        s0, s1 = sorted(float((np.array(p) - a) @ e) for p in f.pontos[q.elemento_id])
        folga = (-s0, s1 - float(np.linalg.norm(b - a)))
        if not all(-0.5 <= g <= PT_ATE for g in folga):
            return None
        iguais.append((folga, _catetos(*f.pontos[q.elemento_id])))
    if not iguais:
        return None
    primeira, catetos = iguais[0]
    for folga, dela in iguais:
        if not any(max(abs(i - j) for i, j in zip(v, primeira)) <= 0.6 for v in (folga, folga[::-1])):
            return None
        if catetos is not None and (dela is None or max(abs(i - j) for i, j in zip(dela, catetos)) > 1.0):
            catetos = None
    return primeira, catetos


def _catetos(p, q) -> tuple[float, float] | None:
    x, y, z = (abs(a - b) for a, b in zip(p, q))
    n = math.dist(p, q)
    if min(x, y) < 0.01 * n:                                      # na parede, ou na cobertura e paralela a um eixo
        a, b = max(x, y), z
    elif z < 0.3 * n:
        a = max(x, y)
        b = math.sqrt(n * n - a * a)
    else:
        return None
    return (a, b) if min(a, b) > 0.02 * n else None
