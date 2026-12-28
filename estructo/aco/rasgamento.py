"""MET.12c: colapso por rasgamento (NBR 8800:2024, 6.5.6) nas chapas parafusadas de uma ligação. Sem Qt.

De cada grupo de parafusos que une as mesmas peças sai a força no plano da chapa. Nas quatro direções da chapa procuram-se os blocos que os
furos podem arrancar por uma borda livre: em U (duas linhas de corte e a tração entre elas), em L (uma linha de corte e a tração até a borda
lateral) e em L duplo (cada linha de fora até a sua borda lateral). Bloco atravessado ou preso por outra peça ou por solda não se solta e não
conta. As hipóteses estão na D-3054; a de tomar só a resultante do grupo, sem o momento, é CONTRA A SEGURANÇA em grupo que gira."""
from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import product

import numpy as np

from estructo.aco import ligacoes as lig

ALARGA = 2.0e-3                                             # m: furo puncionado, 5.2.4.1 a)
FOLGA = 1e-4                                                # m
MENOR_FORCA = 0.1                                           # kN: abaixo disso é resíduo da análise


@dataclass(frozen=True)
class Bloco:
    """Áreas em mm²."""
    forma: str                                              # "U", "L" ou "2L"
    agv: float
    anv: float
    ant: float
    cts: float


def _segmentos_presos(g, p, e: np.ndarray, o: np.ndarray) -> list[np.ndarray]:
    """Onde outra peça da mesma barra, uma solda ou o corte do perfil prende a chapa: segmentos (2, 2) nos eixos dela."""
    from estructo.aco.ligacao_mef import _cortes
    n, local = p.normal, lambda x: (np.atleast_2d(x) - o) @ e[:2].T
    s = []
    for q in g.pecas:
        if q.nome == p.nome or not p.barra or q.barra != p.barra or abs(q.normal @ n) > 0.999:
            continue
        for pol in q.poligonos:
            d = (pol - o) @ n
            s += [local(pol[[k, (k + 1) % len(pol)]]) for k in range(len(pol)) if max(abs(d[k]), abs(d[(k + 1) % len(pol)])) < 1e-4]
    for x in g.extremos:
        if p.barra and x.barra == p.barra:
            s += [local(np.array(c)) for c in _cortes(g, x) if max(abs(float((q - o) @ n)) for q in c) < 1e-4]
    for w in g.soldas:
        if w.de == p.nome or w.na == p.nome:
            s.append(local(np.array([w.a, w.b], float)))
    return s


def _separa(a: np.ndarray, b: np.ndarray, s: np.ndarray) -> bool:
    """A reta da linha presa `s` passa entre os pontos a e b."""
    v = s[1] - s[0]
    lado = lambda x: v[0] * (x[1] - s[0][1]) - v[1] * (x[0] - s[0][0])  # noqa: E731
    return lado(a) * lado(b) < 0


def blocos(regiao, presos: list[np.ndarray], centros: np.ndarray, furos: list[tuple[np.ndarray, float]], u: np.ndarray, t: float) -> list[Bloco]:
    """Os blocos com todos os `centros` que saem no sentido `u` da chapa de espessura `t`. Medidas em m; `furos` são todos os da chapa."""
    from shapely.geometry import LineString, Point, Polygon
    w = np.array([-u[1], u[0]])
    borda = regiao.boundary
    fixos = [LineString(s) for s in presos if np.linalg.norm(s[1] - s[0]) > 1e-6]

    def ate_a_borda(x: np.ndarray, d: np.ndarray) -> float:
        corte = borda.intersection(LineString([x, x + 10 * d]))
        return math.inf if corte.is_empty else Point(*x).distance(corte)

    def liquida(a: np.ndarray, b: np.ndarray) -> float:
        """Comprimento menos os furos que a linha a–b atravessa; o furo da ponta desconta a metade que ela percorre."""
        c = float(np.linalg.norm(b - a))
        v = (b - a) / c
        for x, d in furos:
            s, fora = float((x - a) @ v), abs(float(v[0] * (x - a)[1] - v[1] * (x - a)[0]))
            if fora < d / 2:
                c -= max(0.0, min(s + (d + ALARGA) / 2, np.linalg.norm(b - a)) - max(s - (d + ALARGA) / 2, 0.0))
        return max(c, 0.0)

    s, r = centros @ u, centros @ w
    tras, linhas = s.min(), sorted({round(float(x), 5) for x in r})
    no = lambda x, y: x * u + y * w  # noqa: E731

    n = len(linhas)
    saida = [ate_a_borda(no(tras, y), u) for y in linhas]
    if not math.isfinite(sum(saida)):
        return []
    corte_liquido = [liquida(no(tras, y), no(tras + c, y)) for y, c in zip(linhas, saida)]
    solto = [not any(LineString([no(tras, y), no(tras + c, y)]).intersects(f) for f in fixos) for y, c in zip(linhas, saida)]

    def tracao(a: float, b: float, c: float) -> float | None:
        """Comprimento líquido da fila de trás entre a e b; None se a faixa até a borda, de comprimento c, está presa ou não existe."""
        if not math.isfinite(b - a) or b - a < 1e-6:
            return None
        # as pontas exatas de um lado do bloco caem na borda; o bloco testado encolhe um pouco para dentro
        dentro = Polygon([no(tras, a), no(tras, b), no(tras + c, b), no(tras + c, a)])
        if any(dentro.buffer(-FOLGA).intersects(f) or dentro.buffer(FOLGA).intersection(f).length > 5 * FOLGA for f in fixos):
            return None
        return liquida(no(tras, a), no(tras, b))

    # trechos da fila de trás: da borda à 1ª coluna, entre colunas, da última coluna à borda
    trechos = [tracao(linhas[0] - ate_a_borda(no(tras, linhas[0]), -w), linhas[0], saida[0]),
               *(tracao(linhas[i], linhas[i + 1], min(saida[i:i + 2])) for i in range(n - 1)),
               tracao(linhas[-1], linhas[-1] + ate_a_borda(no(tras, linhas[-1]), w), saida[-1])]

    def montar(forma: str, tracionados: list[bool]) -> Bloco | None:
        """Coluna entre dois trechos tracionados não corta; com um só, corta uma linha; sem nenhum, o parafuso sai sozinho por duas."""
        if any(x and v is None for x, v in zip(tracionados, trechos)):
            return None
        cortes = [2 - tracionados[i] - tracionados[i + 1] for i in range(n)]
        if any(k and not livre for k, livre in zip(cortes, solto)):
            return None
        agv, anv = (sum(k * c for k, c in zip(cortes, x)) for x in (saida, corte_liquido))
        ant = sum(v for x, v in zip(tracionados, trechos) if x)
        return Bloco(forma, 1e6 * t * agv, 1e6 * t * anv, 1e6 * t * ant, 0.5 if forma == "L" and any(tracionados[1:-1]) else 1.0)

    # sem trecho nenhum é a pressão de contato de cada furo; com todos é a seção líquida, que a malha com furos já confere
    entre = [list(x) for x in product((True, False), repeat=n - 1)]
    lista = [montar("U", [False, *x, False]) for x in entre if any(x)]
    lista += [montar("L", x) for y in entre for x in ([False, *y, True], [True, *y, False])]
    lista += [montar("2L", [True, *x, True]) for x in entre if not all(x)]
    return [b for b in lista if b is not None]


def verificar(g, forcas: dict[str, dict[str, np.ndarray]]) -> list[tuple[str, lig.Conferencia]]:
    """(peça, conferência que governa) de um caso. `forcas`: parafuso → peça → força da haste sobre a peça (kN, eixos globais)."""
    from estructo.aco.ligacao_mef import _regiao, furos
    saida = []
    for p in g.pecas:
        daqui = [b for b in g.parafusos if p.nome in b.pecas]
        if not daqui:
            continue
        regiao, e, o = _regiao(p)
        presos = _segmentos_presos(g, p, e, o)
        lista = {n: ((c - o) @ e[:2].T, d) for c, d, n in furos(g, p)}
        borda = (p.poligonos[0][1] - p.poligonos[0][0]) @ e[:2].T
        borda = borda / np.linalg.norm(borda)
        grupos: list[list] = []
        for b in daqui:
            for q in grupos:
                if set(q[0].pecas) == set(b.pecas) and not any(_separa(lista[q[0].nome][0], lista[b.nome][0], s) for s in presos):
                    q.append(b)
                    break
            else:
                grupos.append([b])
        pior: lig.Conferencia | None = None
        for q in grupos:
            # hipótese contra a segurança (D-3054): só a resultante; as forças que se anulam num grupo com momento não chegam ao bloco
            F = sum(forcas[b.nome][p.nome] for b in q) @ e[:2].T
            centros, partes = np.array([lista[b.nome][0] for b in q]), []
            for eixo in (borda, np.array([-borda[1], borda[0]])):
                f = float(F @ eixo)
                cs = [lig.rasgamento_em_bloco(abs(f), b.agv, b.anv, b.ant, p.aco.fy, p.aco.fu, b.cts)
                      for b in (blocos(regiao, presos, centros, list(lista.values()), eixo * np.sign(f), p.t) if abs(f) > MENOR_FORCA else [])]
                if cs:
                    partes.append(max(cs, key=lambda c: c.aproveitamento))
            # direção sem bloco livre: a componente dela não solta nada e fica fora (D-3054)
            if not partes:
                continue
            c = max(partes, key=lambda c: c.aproveitamento)
            if len(partes) == 2:                            # força inclinada: soma quadrática das duas direções
                soma = math.hypot(*(x.aproveitamento for x in partes))
                c = lig.Conferencia(c.titulo, c.item, soma * c.rd, c.rd, passos=(lig.Passo("Fr,Sd", c.sd, "kN"), *c.passos))
            if pior is None or c.aproveitamento > pior.aproveitamento:
                pior = c
        if pior is not None:
            saida.append((p.nome, pior))
    return saida
