"""Trechos da malha da nervurada unidirecional com furo ou capitel (VI.11e3h, D-2556 a D-2558).

A malha lida no TQS (`lajes.macicos_uni`) põe barras curtas nas regiões maciças e corta nervuras no furo. Como no TQS, cada
trecho seguido de uma linha com a mesma seção é dimensionado com o esforço dele: a nervura no retângulo bw × h e a barra
da região maciça no b × h dela. Este módulo lê os trechos na grelha resolvida; quem dimensiona é `lajes.nervurada`.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field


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
    casos = sorted({caso for c in elu for caso, _f in c.parcelas})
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
                for e in cm.estacoes(snap, i):
                    u = float(cm.ponto_da_estacao(snap, e)[k])
                    ef = {caso: cm.esforcos_na_estacao(snap, proc.resultados[caso], e) for caso in casos}
                    for c in elu:
                        m = -sum(f * float(ef[caso][4]) for caso, f in c.parcelas)
                        if m > t.md:
                            t.md, t.combinacao = m, c.nome
                        t.md_neg = max(t.md_neg, -m)
                        if f0 - 1e-6 <= u <= f1 + 1e-6:
                            v = abs(sum(f * float(ef[caso][2]) for caso, f in c.parcelas))
                            cortantes[round(u, 4)] = max(cortantes.get(round(u, 4), 0.0), v)
            t.cortantes = sorted(cortantes.items())
            t.v = max(cortantes.values(), default=0.0)
            if not t.nervura:
                t.capitel = next((j for j, cx in enumerate(caixas_capiteis) if _dentro_da_caixa(t, cx)), None)
            saida.append(t)
    return saida
