"""Trechos da malha da nervurada unidirecional com furo ou capitel (VI.11e3h, D-2556 a D-2558).

A malha lida no TQS (`lajes.macicos_uni`) põe barras curtas nas regiões maciças e corta nervuras no furo. Como no TQS, cada
trecho seguido de uma linha com a mesma seção é dimensionado com o esforço dele: a nervura no retângulo bw × h e a barra
da região maciça no b × h dela. Este módulo lê os trechos na grelha resolvida; quem dimensiona é `lajes.nervurada`.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace


@dataclass
class Trecho:
    """Barras seguidas de uma linha da malha com a mesma seção. Momentos em kN·m na barra (não por metro), ELU."""
    direcao: str
    coord: float           # m, a transversal da linha
    u0: float              # m, ao longo da `direcao`
    u1: float
    b: float               # m: b do retângulo; na nervura, o bw médio
    nervura: bool
    md: float = 0.0        # maior tração embaixo
    combinacao: str = ""
    md_neg: float = 0.0    # maior tração em cima, em módulo
    v: float = 0.0         # maior |V| entre as faces das vigas, kN
    cortantes: list = field(default_factory=list)     # [(u, |V|)] em kN
    capitel: int | None = None                        # índice do capitel em que o trecho está


def _dentro_da_caixa(t: Trecho, caixa) -> bool:
    x0, y0, x1, y1 = caixa
    u, c = (t.u0 + t.u1) / 2, t.coord
    x, y = (u, c) if t.direcao == "x" else (c, u)
    return x0 - 1e-6 <= x <= x1 + 1e-6 and y0 - 1e-6 <= y <= y1 + 1e-6


def ler(proc, painel, caixas_capiteis=()) -> list[Trecho]:
    """Os trechos da laje do `painel`, por direção, linha e posição. `caixas_capiteis`: (x0, y0, x1, y1) de cada região maciça
    de capitel; a barra de seção retangular com o meio dentro dela fica marcada."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    snap = proc.snapshot
    secoes = {s.id: (s.forma, dict(s.dimensoes)) for s in snap.secoes}
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    linhas = defaultdict(list)
    for b in snap.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != painel.laje_id:
            continue
        d = es._direcao(b)
        if d is None:
            continue
        forma, dim = secoes[b.secao_id]
        nervura = forma == "T_nervura"
        largura = (dim["bw_inferior"] + dim["bw_superior"]) / 2 if nervura else float(dim.get("b", 0.0))
        u0, u1 = sorted((snap.no(n).x if d == "x" else snap.no(n).y) for n in (b.no_i, b.no_j))
        linhas[(d, es._alinhamento(snap, b, d, painel))].append((u0, u1, nervura, round(largura, 4), b.id))
    # PG.73: −My e Vz de cada combinação em todas as estações, em bloco
    ests = {i: cm.estacoes(snap, i) for barras in linhas.values() for *_r, i in barras}
    primeira, n = {}, 0
    for i, es_b in ests.items():
        primeira[i] = n
        n += len(es_b)
    grupos_c, preparo = list(ests.items()), {}
    mys, vzs = (cm.esforco_nas_combinacoes(snap, proc.resultados, elu, grupos_c, j, preparo) for j in (4, 2)) if ests else ((), ())
    saida = []
    for (d, coord), barras in sorted(linhas.items()):
        k = 0 if d == "x" else 1
        f0, f1 = painel.faces(d)
        grupos: list = []
        for u0, u1, nervura, largura, i in sorted(barras):
            g = grupos[-1] if grupos else None
            if g and g[0].nervura == nervura and abs(g[0].b - largura) < 1e-4 and u0 - g[0].u1 < 1e-3:
                g[0].u1 = max(g[0].u1, u1)
                g[1].append(i)
            else:
                grupos.append((Trecho(d, coord, u0, u1, largura, nervura), [i]))
        for t, ids in grupos:
            cortantes: dict = {}
            for i in ids:
                for n, p in enumerate(cm.pontos_da_barra(snap, i, ests[i]), start=primeira[i]):
                    u = float(p[k])
                    for c, my, vz in zip(elu, mys, vzs):
                        m = -my[n]
                        if m > t.md:
                            t.md, t.combinacao = m, c.nome
                        t.md_neg = max(t.md_neg, -m)
                        if f0 - 1e-6 <= u <= f1 + 1e-6:
                            v = abs(vz[n])
                            cortantes[round(u, 4)] = max(cortantes.get(round(u, 4), 0.0), v)
            t.cortantes = sorted(cortantes.items())
            t.v = max(cortantes.values(), default=0.0)
            if not t.nervura:
                t.capitel = next((j for j, cx in enumerate(caixas_capiteis) if _dentro_da_caixa(t, cx)), None)
            saida.append(t)
    return saida


PERTO_DO_APOIO = 0.30      # m da face: o trecho que começa ali apoia na viga (a primeira peça inteira fica depois disso)
B_MINIMA = 0.06           # m: a tira maciça mais estreita não recebe barra; o momento dela vai para a linha encostada (D-2558)


def juntar_tiras(trechos: list) -> None:
    """A tira junto do furo em que não cabe barra (menos de `B_MINIMA`) passa o momento para a nervura ou linha paralela
    encostada nela (a mais perto com trecho no meio dela)."""
    for t in trechos:
        if t.nervura or t.capitel is not None or t.b >= B_MINIMA:
            continue
        meio = (t.u0 + t.u1) / 2
        vizinhas = [q for q in trechos if q is not t and q.direcao == t.direcao and q.b >= B_MINIMA
                    and q.u0 <= meio <= q.u1]
        if vizinhas:
            q = min(vizinhas, key=lambda q: abs(q.coord - t.coord) - q.b / 2)
            q.md += t.md
            q.md_neg += t.md_neg


def juntar_encostadas(trechos: list) -> list:
    """As linhas maciças fora do capitel, com as encostadas lado a lado e de mesmo comprimento juntas numa só (a tira do furo
    da L5: 20 + 60 + 20 cm): menos posições iguais no desenho. O momento é o maior por metro vezes a largura junta."""
    saida: list = []
    for t in sorted((t for t in trechos if not t.nervura and t.capitel is None and t.b >= B_MINIMA),
                    key=lambda t: (t.direcao, t.u0, t.u1, t.coord)):
        q = saida[-1] if saida else None
        if q and (q.direcao, q.u0, q.u1) == (t.direcao, t.u0, t.u1) and abs(t.coord - q.coord - (t.b + q.b) / 2) < 2e-3:
            b, cortantes = q.b + t.b, {}
            for r in (q, t):                          # o maior V por metro em cada ponto vezes a largura junta
                for u, v in r.cortantes:
                    cortantes[u] = max(cortantes.get(u, 0.0), v / r.b * b)
            q = saida[-1] = replace(q, coord=round(q.coord - q.b / 2 + b / 2, 4), b=b, v=max(q.v / q.b, t.v / t.b) * b,
                                    cortantes=sorted(cortantes.items()),
                                    md=max(q.md / q.b, t.md / t.b) * b, md_neg=max(q.md_neg / q.b, t.md_neg / t.b) * b,
                                    combinacao=q.combinacao if q.md / q.b >= t.md / t.b else t.combinacao)
        else:
            saida.append(t)
    return sorted(saida, key=lambda t: (t.direcao, t.coord, t.u0))


def faixas_das_nervuras(trechos: list, faixas: list, direcao: str, intereixo: float, do_trecho: dict) -> list:
    """Uma `faixas.Faixa` por trecho de nervura, com o momento dele e a largura tributária da linha; `do_trecho` recebe
    id(faixa) → trecho."""
    from estructo.lajes import faixas as fx
    larguras = {round(f.coord, 3): f.largura for f in faixas}
    saida = []
    for t in trechos:
        if t.nervura and t.direcao == direcao:
            b = min(larguras.get(round(t.coord, 3), intereixo), intereixo)
            f = fx.Faixa(direcao, t.coord, b, t.md / b, t.combinacao, m_barra=t.md)
            do_trecho[id(f)] = t
            saida.append(f)
    return saida


def pontas(t: Trecho, trechos: list, painel, cobrimento: float) -> tuple[tuple, tuple]:
    """((início, fim), (no furo?, no furo?)) da barra do trecho `t`. None: ela segue até o apoio, também atravessando o capitel. Fora
    disso para na borda de fora da linha transversal em que o trecho termina, menos o cobrimento."""
    g0, g1 = painel.faces(t.direcao)
    saida, furo = [], []
    for u, face, sinal in ((t.u0, g0, -1), (t.u1, g1, 1)):
        segue = any(q is not t and q.direcao == t.direcao and abs(q.coord - t.coord) < 1e-3
                    and abs((q.u1 if sinal < 0 else q.u0) - u) < 1e-3 for q in trechos)
        if segue or abs(u - face) <= PERTO_DO_APOIO:
            saida.append(None)
            furo.append(False)
            continue
        borda = u + sinal * max((q.b for q in _cruzam(t, u, trechos)), default=0.0) / 2
        saida.append(round(borda - sinal * cobrimento, 4))
        furo.append(any(_na_face_do_furo(r, t, borda) for r in getattr(painel, "furos", ()) or ()))
    return tuple(saida), tuple(furo)


def _cruzam(t: Trecho, u: float, trechos: list) -> list:
    return [q for q in trechos if q.direcao != t.direcao and abs(q.coord - u) < 1e-3
            and q.u0 - 1e-3 <= t.coord <= q.u1 + 1e-3]


def _na_face_do_furo(furo, t: Trecho, borda: float) -> bool:
    """A `borda` (ao longo do trecho) é uma face do furo (x0, y0, x1, y1) e o trecho passa na largura dele?"""
    x0, y0, x1, y1 = furo
    (u0, u1), (t0, t1) = ((x0, x1), (y0, y1)) if t.direcao == "x" else ((y0, y1), (x0, x1))
    return min(abs(borda - u0), abs(borda - u1)) < 0.005 and t0 - 1e-3 <= t.coord <= t1 + 1e-3
