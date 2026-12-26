"""MET.37: o que a folha do pilar metálico diz para a montagem: a elevação do topo e do pé, a letra de cada face e onde ele fica. Sem Qt.

A forma é a do manual «Desenho de Estruturas Metálicas» (CBS SENAI, 1979, parte 1, páginas 227 a 230): as faces A, B, C e D, na ordem em que as
vistas saem no desenho, e o esquema dos pilares nos eixos, com o norte.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import N_COTA, N_EIXO, N_OCULTA, N_PERFIL, N_QUADRO, N_SUBTITULO, SUBTITULO_MM, TRACO_PONTO, _Folha, _largura, _tracejar
from estructo.desenho import documento as dd
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.elementos import DesenhoPlanta

EU, EV = np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0])
FACES = (("A", -EV), ("B", -EU), ("C", EV), ("D", EU))           # a letra e a normal da face, nos eixos da peça: A e C nas mesas, B e D na alma
ESQUEMA_MM = (38.0, 30.0)                                        # mm no papel: o maior tamanho do esquema, entre os pilares das pontas
SIMBOLO_MM, BOLHA_MM, JUNTO_MM, ALEM_MM = 3.6, 2.4, 9.0, 7.0                   # a altura do pilar no esquema; o raio da bolha do eixo; menos que isso entre pilares, sem o nome


def face_de(normal) -> str:
    """A letra da face que olha para `normal` (nos eixos da peça)."""
    return max(FACES, key=lambda x: float(x[1] @ np.asarray(normal, float)))[0]


def letra(f: _Folha, c, nome: str, altura: float = 3.0) -> None:
    f.prim(N_QUADRO, "Círculo", [tuple(c)], raio=(altura / 2 + 1.1) * f.mm)
    f.texto(N_QUADRO, nome, tuple(c), altura_mm=altura)


def niveis(marca) -> list[tuple[float, float]] | None:
    """[(s na peça, z no edifício em mm)] do pé e do topo acabados; None: os pilares da marca ficam em elevações diferentes ou não são de prumo."""
    todos = []
    for q in marca.pecas:
        es = q.origem[1]
        if abs(es[2]) < 0.999:
            return None
        todos.append([(float(s), float(q.origem[0][2] + s * es[2])) for s in q.acabado])
    if any(abs(a[1] - b[1]) > 0.5 for t in todos for a, b in zip(t, todos[0])):
        return None
    return todos[0]


def em_planta(q) -> tuple[float, float]:
    o = q.origem[0]
    return float(o[0]) / 1000, float(o[1]) / 1000


def _contorno(perfil: str) -> list:
    p = pf.catalogo().get(perfil)
    c = pf.contorno_vivo(p) if p is not None else []
    return c or [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]


def _escala(o) -> tuple:
    """(pilares: (ponto em m, peça, marca), canto de baixo, canto de cima, mm do papel por metro da obra)."""
    todos = [(em_planta(q), q, m) for m in o.f.pilares for q in m.pecas if hasattr(q, "origem")]
    pts = np.array([p for p, _q, _m in todos])
    a, b = pts.min(axis=0), pts.max(axis=0)
    return todos, a, b, min(ESQUEMA_MM[0] / max(b[0] - a[0], 1e-6), ESQUEMA_MM[1] / max(b[1] - a[1], 1e-6), SIMBOLO_MM * 1.5)


def altura(o) -> float:
    """mm no papel que o esquema ocupa."""
    _todos, a, b, k = _escala(o)
    return 8.0 + 2 * BOLHA_MM + 1.7 * ALEM_MM + 5.0 + (b[1] - a[1]) * k


def esquema(o, f: _Folha, marca, x: float, y: float) -> tuple[float, float]:
    """O esquema de localização com o canto de cima à esquerda dado: os pilares nos eixos, os da marca cheios, com o nome e a letra da face A.
    Devolve (borda direita, fundo)."""
    mm = f.mm
    todos, (ax, ay), (bx, by), k = _escala(o)
    todos, k = [(p, q, m is marca) for p, q, m in todos], k * mm
    f.texto(N_SUBTITULO, "LOCALIZAÇÃO", (x, y - 2.0 * mm), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    alem = ALEM_MM * mm
    x0, y1 = x + alem + 2 * BOLHA_MM * mm, y - 8.0 * mm - 2 * BOLHA_MM * mm - alem
    P = lambda q: (x0 + (q[0] - ax) * k, y1 + (q[1] - by) * k)                                                             # noqa: E731
    (dx, dy), (ex, ey) = P((ax, ay)), P((bx, by))
    exs, eys = mv.ortogonais(o.eixos)
    r = BOLHA_MM * mm
    for em_pe, lista in ((True, exs), (False, eys)):
        a, b = (ax, bx) if em_pe else (ay, by)
        ultimo = None
        for v, nome in lista:
            c = P((v, 0.0))[0] if em_pe else P((0.0, v))[1]
            if not a - 0.05 <= v <= b + 0.05 or (ultimo is not None and c - ultimo < 2.1 * r):
                continue
            ultimo = c
            p, q = ((c, dy - 0.7 * alem), (c, ey + alem)) if em_pe else ((ex + 0.7 * alem, c), (dx - alem, c))
            _tracejar(f, N_EIXO, p, q, TRACO_PONTO)
            centro = (c, q[1] + r) if em_pe else (q[0] - r, c)
            f.prim(N_EIXO, "Círculo", [centro], raio=r)
            f.texto(N_EIXO, nome, centro, altura_mm=2.5 if len(nome) < 3 else 1.8)
    juntos = min((math.dist(P(p), P(q)) for i, (p, _a, m) in enumerate(todos) if m for j, (q, _b, _n) in enumerate(todos) if i != j), default=1e9) < JUNTO_MM * mm
    for p, q, dela in todos:
        c = np.array(P(p))
        eu, ev = (np.array(q.origem[i][:2], float) for i in (2, 3))
        forma = np.array(_contorno(getattr(q, "perfil", "")), float)
        t = SIMBOLO_MM * mm / float(np.ptp(forma, axis=0).max())
        lados = [tuple(c + t * (u * eu + v * ev)) for u, v in forma]
        f.prim(N_PERFIL if dela else N_OCULTA, "Polilinha", lados, fechada=True)
        if dela:                                                         # cheio, como o furo cheio: é o que a folha detalha
            f.objetos.append(dd.ObjetoDesenho(nivel=N_PERFIL, anotacao=DesenhoPlanta(tipo="Hachura", pontos=lados, padrao_hachura="Sólida")))
        if not dela or juntos:
            continue
        n = FACES[0][1][1] * eu + FACES[0][1][2] * ev                    # para onde a face A olha; o nome fica do outro lado
        f.texto(N_QUADRO, marca.marca, (c[0] + 2.8 * mm, c[1] + (4.6 if n[1] < -0.3 else -4.6) * mm), alinhar="esquerda")
        lugar = tuple(c + 4.6 * mm * n + 2.2 * mm * np.array([1.0 if abs(n[0]) < 0.5 else 0.0, 1.0 if abs(n[0]) >= 0.5 else 0.0]))
        f.texto(N_COTA, "A", lugar, altura_mm=1.8)
        f.prim(N_COTA, "Círculo", [lugar], raio=1.5 * mm)
    direita = ex + 0.7 * alem
    # o norte
    a = getattr(o, "norte", 0.0)
    d, g = np.array([math.sin(a), math.cos(a)]), np.array([math.cos(a), -math.sin(a)])
    c = np.array([max(x + (_largura("LOCALIZAÇÃO", SUBTITULO_MM) + 7.0) * mm, direita - 3.0 * mm), y + 1.0 * mm])          # ao lado do título
    f.prim(N_COTA, "Linha", [tuple(c - 4.0 * mm * d), tuple(c + 4.0 * mm * d)])
    f.prim(N_COTA, "Polilinha", [tuple(c + 4.0 * mm * d), tuple(c + 1.4 * mm * d + 1.0 * mm * g), tuple(c + 1.4 * mm * d - 1.0 * mm * g)], fechada=True)
    f.texto(N_COTA, "N", tuple(c + 6.0 * mm * d), altura_mm=2.5)
    fundo = dy - 0.7 * alem - 3.0 * mm
    nota = "O círculo com A fica do lado da face A."
    if juntos:
        nota = f"Os da marca {marca.marca} em traço cheio."
    f.texto(N_QUADRO, nota, (x, fundo), alinhar="esquerda")
    return max(direita, float(c[0]) + 3.0 * mm, x + _largura(nota, sd.TEXTO_MM) * mm), fundo - 2.0 * mm
