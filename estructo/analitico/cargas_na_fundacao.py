"""D-4280 (VI.11j9): a carga do trecho da viga que fica sobre a sapata ou o bloco. Sem Qt; kN, m.

Na planta da fundação a viga deforma a partir do contorno do bloco ou do topo da sapata menos 0,3·h (D-3121 e D-4237), e o trecho rígido não leva
carga no pórtico (D-2238 e D-2330), como no TQS. No pilar o que se perde são centímetros; na fundação, até a meia largura dela, e nada somava essa
carga na verificação da sapata e das estacas. Aqui ela vira força no nó a que o trecho rígido se liga, com o momento do braço em planta (r × F;
Beer e Johnston, *Vector Mechanics for Engineers*, 3.17): segue pela reação do apoio à verificação da fundação e à planta de cargas, sem mudar os
esforços da viga. O trecho dentro do pilar que toda viga deixa sem carga (até a face menos 0,3·h) segue fora.

- Carga distribuída no eixo inteiro: a densidade do eixo, a mesma do trecho deformável.
- Peso próprio: só a altura da viga que fica fora do volume da fundação, que já pesa na verificação dela.
- Carga em trecho da viga (D-467): já chega pela ponta da barra (`cargas._trechos_no_portico`), e não entra aqui.
"""
from __future__ import annotations

import math

from estructo.analitico import contrato as ct
from estructo.geometria import poligonos as pg

MOTIVO = "carga_sobre_a_fundacao"


def _cortes(eixo, acum, poli) -> list[float]:
    """Abscissas em que o eixo corta o contorno."""
    from estructo.analitico.portico import _corte_segmentos
    ts = ((acum[i], math.dist(a, b), _corte_segmentos(a, b, c, d)) for i, (a, b) in enumerate(zip(eixo, eixo[1:]))
          for c, d in zip(poli, [*poli[1:], poli[0]]))
    return [s + t * comp for s, comp, t in ts if t is not None]


def _dentro(eixo, poli) -> list[tuple[float, float]]:
    """Os trechos [s0, s1] do eixo dentro do contorno."""
    from estructo.analitico.portico import _acumulados, _ponto_em
    acum = _acumulados(eixo)
    marcas = sorted({0.0, *acum, *_cortes(eixo, acum, poli)})
    saida: list[tuple[float, float]] = []
    for s0, s1 in zip(marcas, marcas[1:]):
        if s1 - s0 > pg.TOL and pg.ponto_no_poligono(_ponto_em(eixo, (s0 + s1) / 2), poli) != pg.FORA:
            if saida and abs(saida[-1][1] - s0) <= pg.TOL:
                saida[-1] = (saida[-1][0], s1)
            else:
                saida.append((s0, s1))
    return saida


def _menos(trechos, fora) -> list[tuple[float, float]]:
    for a, b in fora:
        trechos = [t for s0, s1 in trechos for t in ((s0, min(s1, a)), (max(s0, b), s1)) if t[1] - t[0] > pg.TOL]
    return trechos


def _abscissa(eixo, ponto) -> float:
    """Abscissa da projeção do ponto no eixo (a mais próxima)."""
    melhor, acum = (math.inf, 0.0), 0.0
    for a, b in zip(eixo, eixo[1:]):
        comp = math.dist(a, b)
        t = max(0.0, min(1.0, ((ponto[0] - a[0]) * (b[0] - a[0]) + (ponto[1] - a[1]) * (b[1] - a[1])) / comp ** 2))
        melhor = min(melhor, (math.dist(ponto[:2], (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))), acum + t * comp))
        acum += comp
    return melhor[1]


def fundacoes_da_planta(edificio, pav, cota: float) -> list[tuple[list, float, float]]:
    """(contorno em planta, cota do fundo, cota do topo) dos blocos e sapatas; do topo plano da sapata, onde a viga se apoia."""
    from estructo.modelo import blocos as mb
    from estructo.modelo import sapatas as ms
    pares = [(mb.contorno_na_planta(f), f) for f in getattr(pav, "blocos", ()) or ()] + \
            [(ms.topo_na_planta(edificio, pav.id, f), f) for f in getattr(pav, "sapatas", ()) or ()]
    return [(list(c), cota - float(f.desnivel_topo) - float(f.altura), cota - float(f.desnivel_topo)) for c, f in pares if len(c) >= 3]


def da_viga(geo, r, ocorrencia: int, barras, fundacoes, pilares, recuo: float, topo: float, densidades: dict, peso) -> list[ct.CargaNodal]:
    """As cargas nos nós da viga resolvida `r` com as barras `barras`. `pilares`: contornos das seções na planta; `recuo`: 0,3·h; `topo`: cota do topo
    da viga; `densidades`: {caso: kN/m}; `peso`: kN/m do peso próprio, ou None quando ele já se espalha inteiro (D-2330 desligada)."""
    from estructo.analitico.portico import _eixo_analitico, _ponto_em
    eixo = _eixo_analitico(r.pontos, r.b, r.alinhamento, r.excentricidade)
    total = pg.comprimento(eixo)
    cheias, pontas = [], []
    for b in barras:
        a, c, _comp = geo.trecho(b.id)
        s = sorted(((_abscissa(eixo, a), b.no_i), (_abscissa(eixo, c), b.no_j)))
        cheias.append((s[0][0], s[1][0]))
        pontas += s
    if not pontas:
        return []
    no_pilar = []
    for poli in pilares:
        no_pilar += [(a + (recuo if a > pg.TOL else 0.0), b - (recuo if b < total - pg.TOL else 0.0)) for a, b in _dentro(eixo, poli)]
    no_pilar = [(a, b) for a, b in no_pilar if b - a > pg.TOL]
    vazios = _menos([(0.0, total)], cheias)
    # entre duas barras, metade do trecho sem carga para cada nó, quando os nós são diferentes
    vazios = [(a, b) for v in vazios for a, b in _partir(v, pontas)]
    somas: dict = {}
    vistos: list = []                                   # onde duas fundações se cobrem, a carga entra uma vez
    for contorno, z0, z1 in fundacoes:
        trechos = _menos(_dentro(eixo, contorno), vistos)
        vistos += trechos
        livre = max(0.0, 1.0 - max(0.0, min(topo, z1) - max(topo - r.h, z0)) / r.h)
        por_caso = {**densidades, **({"PP": peso * livre} if peso else {})}
        for a, b in vazios:
            for s0, s1 in _menos([(max(a, x), min(b, y)) for x, y in trechos if min(b, y) - max(a, x) > pg.TOL], no_pilar):
                meio, comp = (s0 + s1) / 2, s1 - s0
                no = min(pontas, key=lambda p: (abs(p[0] - meio), p[1]))[1]
                p, n = _ponto_em(eixo, meio), geo.nos[no]
                for caso, q in por_caso.items():
                    if abs(q) * comp <= 1e-9:
                        continue
                    f = -q * comp
                    x = somas.setdefault((caso, no), [0.0, 0.0, 0.0])
                    x[0] += f
                    x[1] += (p[1] - n[1]) * f           # (r × F)x = y·Fz
                    x[2] -= (p[0] - n[0]) * f           # (r × F)y = −x·Fz
    origem = (ct.OrigemAnalitica(r.id, r.revisao, "carga", None, ocorrencia, 1, MOTIVO),)
    return [ct.CargaNodal(ct.id_curto("CF", caso, no, r.id, ocorrencia), caso, no, (0.0, 0.0, f), (mx, my, 0.0), origem)
            for (caso, no), (f, mx, my) in sorted(somas.items())]


def _partir(vazio, pontas):
    a, b = vazio
    antes = [no for s, no in pontas if abs(s - a) <= pg.TOL]
    depois = [no for s, no in pontas if abs(s - b) <= pg.TOL]
    if not antes or not depois or set(antes) & set(depois):
        return [(a, b)]
    return [(a, (a + b) / 2), ((a + b) / 2, b)]
