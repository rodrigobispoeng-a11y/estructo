"""Força cortante da laje maciça sem armadura transversal (NBR 6118:2023, 19.4.1; D-4174). Sem Qt; kN/m e m.

VSd ≤ VRd1 = τRd·k·(1,2 + 40·ρ1)·bw·d, por metro de laje, em toda seção das barras da grelha dela:
- VSd: o cortante de ELU das barras de cada combinação somado numa faixa de `FAIXA` (1 m) de linhas vizinhas da malha e dividido pela largura
  delas (a tributária, que fecha o equilíbrio). A média é porque a grelha troca cortante entre as linhas vizinhas do bordo livre (a torção
  do canto: na laje de uma direção a linha da ponta sai com três vezes o valor da faixa e a segunda com quase nada). Onde há menos de 1 m
  livre entre apoios, é a média do que há. A grelha da laje em balanço chega com o γn nas combinações (`balanco.com_gama_n`);
- onde: da seção a d da face da viga, do muro ou da cortina para dentro (19.4.1) e fora de 2d do pilar e do capitel, onde vale a punção (19.5);
- d: a menor altura útil das camadas da laje; ρ1 = 0 (hipótese a favor da segurança: não conta a armadura ancorada além da seção, que em
  laje com a taxa mínima daria 5 % a mais); k = 1,6 − d ≥ 1, com toda a armadura chegando ao apoio."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

COMPONENTE_V = 2          # Vz da barra de grelha
FAIXA = 1.0               # m, a largura em que o cortante se distribui
LADO = 1e-4               # m, a distância da seção ao nó, de cada lado
FOLGA_LINHAS = 0.02       # m, além da largura maior, entre duas linhas vizinhas (a da borda tem só meia largura)
TOL = 1e-6


@dataclass(frozen=True)
class CortanteMacica:
    """A seção que governa: a de maior VSd (o VRd1 é um só na laje)."""
    v: float                      # kN/m, VSd
    vrd1: float                   # kN/m
    d: float                      # m
    combinacao: str
    direcao: str                  # da barra da grelha, "x" ou "y"
    ponto: tuple[float, float]    # m, na planta

    @property
    def ok(self) -> bool:
        return self.v <= self.vrd1 + 1e-9


def zonas_dos_apoios(pavimento, contorno, pilares, capiteis, d: float):
    """A região em que o cortante da laje de `contorno` não se confere: as vigas, os muros e as cortinas com d em volta; os `pilares` e os
    `capiteis` (polígonos) com 2d. Só os apoios perto dela; None sem apoio nenhum."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union

    from estructo.lajes import volvente
    from estructo.modelo import contorno_lajes as cl
    xs, ys = [q[0] for q in contorno], [q[1] for q in contorno]

    def perto(pontos, folga: float) -> bool:
        px, py = [q[0] for q in pontos], [q[1] for q in pontos]
        return (min(px) - folga <= max(xs) and max(px) + folga >= min(xs) and min(py) - folga <= max(ys) and max(py) + folga >= min(ys))
    zonas = []
    for a, b, direita, esquerda in cl._faixas_laterais(pavimento.vigas, ()):
        comprimento = float(np.hypot(b[0] - a[0], b[1] - a[1]))
        if comprimento <= TOL:
            continue
        nx, ny = -(b[1] - a[1]) / comprimento, (b[0] - a[0]) / comprimento
        faixa = [(p[0] + q * nx, p[1] + q * ny) for p, q in ((a, direita), (b, direita), (b, esquerda), (a, esquerda))]
        if perto(faixa, d):
            zonas.append(Polygon(faixa).buffer(d, join_style="mitre"))
    zonas += [LineString(eixo).buffer(meia + d, cap_style="flat") for _m, eixo, meia in volvente._linhas_rigidas(pavimento)
              if len(eixo) > 1 and perto(eixo, meia + d)]
    zonas += [Polygon(p).buffer(2.0 * d) for p in (*pilares, *capiteis) if len(p) >= 3 and perto(p, 2.0 * d)]
    return unary_union(zonas) if zonas else None


def verificar(proc, laje_id: str, d: float, fck: float, zonas) -> CortanteMacica | None:
    """A seção mais solicitada da laje na grelha resolvida `proc`; None quando toda barra dela fica nas `zonas` dos apoios."""
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    from estructo.lajes.trelicada import vrd1
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    por_direcao: dict[str, list] = {}
    for b in proc.snapshot.barras:
        if b.tipo == "grelha_laje" and b.origem[0].elemento_id == laje_id and es._direcao(b) is not None and (b.largura_tributaria or 0) > 0:
            por_direcao.setdefault(es._direcao(b), []).append(b)
    melhor = None
    for direcao, barras in por_direcao.items() if elu else ():
        achado = _na_direcao(proc, barras, elu, zonas)
        if achado is not None and (melhor is None or achado[0] > melhor[0] + 1e-9):
            melhor = (*achado[:2], direcao, achado[2])
    return None if melhor is None else CortanteMacica(melhor[0], vrd1(1.0, d, 0.0, fck), d, *melhor[1:])


def _na_direcao(proc, barras, elu, zonas):
    """(VSd, combinação, ponto) da faixa de `FAIXA` mais solicitada entre as `barras` de uma direção da malha; None sem barra fora das
    `zonas`. s: ao longo das barras; c: a transversal."""
    import shapely

    from estructo.analitico import combinacoes as cm
    snap = proc.snapshot
    pontas = np.array([[(n.x, n.y) for n in (snap.no(b.no_i), snap.no(b.no_j))] for b in barras], float)
    vetores = pontas[:, 1] - pontas[:, 0]
    comprimentos = np.hypot(vetores[:, 0], vetores[:, 1])
    maior = int(np.argmax(comprimentos))
    if comprimentos[maior] <= TOL:
        return None
    u = vetores[maior] / comprimentos[maior]
    w = np.array((-u[1], u[0]))
    sentido = np.where(vetores @ u >= 0, 1.0, -1.0)
    inicio, c = pontas[:, 0] @ u, pontas.mean(axis=1) @ w
    s0, s1 = np.minimum(inicio, pontas[:, 1] @ u), np.maximum(inicio, pontas[:, 1] @ u)
    livres = shapely.linestrings(pontas)
    if zonas is not None:
        shapely.prepare(zonas)
        tocam = shapely.intersects(zonas, livres)
        livres[tocam] = shapely.difference(livres[tocam], zonas)
    trechos = [[tuple(sorted(float(np.array(q) @ u) for q in (p.coords[0], p.coords[-1]))) for p in shapely.get_parts(g)
                if p.length > 3.0 * LADO] for g in livres]
    # as seções: dos dois lados de cada ponta de trecho livre (nos nós o esforço salta)
    secoes = np.unique(np.round([q for g in trechos for a, b in g for q in (a + LADO, b - LADO)], 5))
    if not len(secoes):
        return None
    ests = [cm.estacoes(snap, b.id) for b in barras]
    esforcos = np.array(cm.esforco_nas_combinacoes(snap, proc.resultados, elu, [(b.id, e) for b, e in zip(barras, ests)], COMPONENTE_V))
    linhas: dict[int, list] = {}                                 # seção → [(c, largura, livre, V das combinações)]
    n = 0
    for k, (b, e) in enumerate(zip(barras, ests)):
        da_barra = esforcos[:, n:n + len(e)]
        n += len(e)
        primeira, ultima = np.searchsorted(secoes, (s0[k] + TOL, s1[k] - TOL))
        if primeira == ultima:
            continue
        x = np.array([q.x for q in e], float) * comprimentos[k] / max(e[-1].x, TOL)
        for i in range(primeira, ultima):
            if not any(p - TOL <= secoes[i] <= q + TOL for p, q in trechos[k]):
                continue                                         # sobre o apoio: a faixa acaba antes dela
            t = abs(secoes[i] - inicio[k])
            m = min(max(int(np.searchsorted(x, t)) - 1, 0), len(x) - 2)
            passo = x[m + 1] - x[m]
            r = (t - x[m]) / passo if passo > TOL else 0.0
            linhas.setdefault(i, []).append((c[k], float(b.largura_tributaria), sentido[k] * (da_barra[:, m] * (1.0 - r) + da_barra[:, m + 1] * r)))
    melhor = None
    for i, itens in linhas.items():
        itens.sort(key=lambda q: q[0])
        cs, larguras = np.array([q[0] for q in itens]), np.array([q[1] for q in itens])
        soma = np.cumsum(np.vstack([np.zeros(len(elu)), *(q[2] for q in itens)]), axis=0)
        acumulada = np.concatenate([[0.0], np.cumsum(larguras)])
        quebras = np.flatnonzero(np.diff(cs) > np.maximum(larguras[:-1], larguras[1:]) + FOLGA_LINHAS) + 1
        for a, z in zip([0, *quebras], [*quebras, len(itens)]):  # linhas vizinhas, sem apoio nem furo entre elas
            fim = np.searchsorted(acumulada, acumulada[a:z] + FAIXA - TOL)
            de = np.arange(a, z)[fim <= z]
            ate = fim[fim <= z]
            if not len(de):                                      # menos que a faixa inteira: tudo o que há
                de, ate = np.array([a]), np.array([z])
            medias = np.abs(soma[ate] - soma[de]) / (acumulada[ate] - acumulada[de])[:, None]
            j, k = np.unravel_index(int(np.argmax(medias)), medias.shape)
            if melhor is None or medias[j, k] > melhor[0] + 1e-9:
                ponto = secoes[i] * u + 0.5 * (cs[de[j]] + cs[ate[j] - 1]) * w
                melhor = float(medias[j, k]), elu[k].nome, (round(float(ponto[0]), 3), round(float(ponto[1]), 3))
    return melhor


__all__ = ["CortanteMacica", "verificar", "zonas_dos_apoios"]
