"""PRE.10b (D-3616): o radier do edifício pré-moldado pela envoltória da estrutura acabada com as etapas de montagem. Sem Qt.

Cada etapa é lida como a estrutura acabada (`radier.ler_do_portico`), com os pilares de pé nela, e guardada em `CalculoDaEtapa.radiers`. O
dimensionamento é um só: tensão, recalque, distorção, cortante, punção e carga das estacas pela pior combinação de todas, com o nome da etapa
nela; o momento de cada trecho da malha, pelo maior.

A malha da etapa pode ter outras linhas, porque elas passam pelos pilares. O trecho da etapa vai aos da estrutura acabada na mesma linha; sem
linha igual, aos das faixas que ele toca; sem nenhuma, ao mais perto. O pico da etapa nunca se perde.
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.fundacoes import radier as ra

TOL = 1e-6
MESMA_LINHA = 0.002           # m


def das_etapas(portico, laje_id: str) -> list:
    """As `radier.Leitura` do radier nas etapas em que ele já recebe pilar."""
    return [r.radiers[laje_id] for r in getattr(portico, "etapas", ()) if laje_id in r.radiers]


def com_o_nome(leitura, marcar, no_modelo):
    """A leitura da etapa com as combinações marcadas (`marcar`: nome → nome com o da etapa) e os pilares do modelo."""
    def chaves(d: dict) -> dict:
        return {marcar(c): v for c, v in d.items()}
    s = leitura.solo
    solo = replace(s, nos=tuple(replace(n, tensao=chaves(n.tensao), recalque=chaves(n.recalque)) for n in s.nos), comb_maxima=marcar(s.comb_maxima),
                   media=chaves(s.media), comb_taxa=s.comb_taxa and marcar(s.comb_taxa))
    estacas = [replace(e, cargas=chaves(e.cargas), horizontais=chaves(e.horizontais), recalques=chaves(e.recalques),
                       elu=[(marcar(c), *resto) for c, *resto in e.elu], comb_taxa=e.comb_taxa and marcar(e.comb_taxa)) for e in leitura.estacas]
    return ra.Leitura(solo, estacas, leitura.trechos, leitura.cortantes,
                      {no_modelo(p): [(marcar(c), *resto) for c, *resto in es] for p, es in leitura.esforcos.items()})


def envoltoria(acabada, etapas: list):
    """A `radier.Leitura` com que o radier é dimensionado."""
    for etapa in etapas:
        esforcos = {p: list(es) for p, es in acabada.esforcos.items()}
        for p, es in etapa.esforcos.items():
            esforcos.setdefault(p, []).extend(es)
        acabada = ra.Leitura(_solo(acabada.solo, etapa.solo), _estacas(acabada.estacas, etapa.estacas), _trechos(acabada.trechos, etapa.trechos),
                             [*acabada.cortantes, *etapa.cortantes], esforcos)
    return acabada


def _solo(a, b):
    """Os extremos dos dois. Cada nó de `a` leva também as combinações de `b`, do nó mais perto (o mesmo, quando a malha não muda)."""
    nos = []
    for n in a.nos:
        o = min(b.nos, key=lambda z: math.dist((n.x, n.y), (z.x, z.y)))
        nos.append(replace(n, tensao=n.tensao | o.tensao, recalque=n.recalque | o.recalque))
    da_taxa = b if (b.taxa or 0.0) > (a.taxa or 0.0) else a
    da_maxima = b if b.maxima > a.maxima else a
    da_distorcao = b if b.distorcao > a.distorcao else a
    return replace(a, nos=tuple(nos), maxima=da_maxima.maxima, comb_maxima=da_maxima.comb_maxima, minima=min(a.minima, b.minima), taxa=da_taxa.taxa,
                   comb_taxa=da_taxa.comb_taxa, tensao_taxa=da_taxa.tensao_taxa, limite_taxa=da_taxa.limite_taxa, media=a.media | b.media,
                   recalque_max=max(a.recalque_max, b.recalque_max), recalque_min=min(a.recalque_min, b.recalque_min),
                   distorcao=da_distorcao.distorcao, par_distorcao=da_distorcao.par_distorcao, descolada=max(a.descolada, b.descolada))


def _estacas(a: list, b: list) -> list:
    """Sem admissível para uma das cargas (a tração sem sondagem), a taxa segue sem valor: o radier não é aprovado."""
    da_etapa = {e.mola.id: e for e in b}
    saida = []
    for e in a:
        o = da_etapa[e.mola.id]
        pior = max((e, o), key=lambda z: math.inf if z.taxa is None else z.taxa)
        saida.append(replace(e, cargas=e.cargas | o.cargas, horizontais=e.horizontais | o.horizontais, recalques=e.recalques | o.recalques,
                             elu=[*e.elu, *o.elu], taxa=pior.taxa, comb_taxa=pior.comb_taxa))
    return saida


def _maiores(d: dict, outros: list[dict]) -> dict:
    return {f: max([d.get(f, 0.0), *(o.get(f, 0.0) for o in outros)]) for f in {*d, *(f for o in outros for f in o)}}


def _trechos(acabados: list, da_etapa: list) -> list:
    por_direcao = {d: [k for k, z in enumerate(acabados) if z.direcao == d] for d in ("x", "y")}
    recebe: dict[int, list] = {}
    for z in da_etapa:
        ks = por_direcao[z.direcao]
        tocam = [k for k in ks if abs(acabados[k].t - z.t) < (acabados[k].largura + z.largura) / 2.0 - TOL
                 and min(acabados[k].s1, z.s1) - max(acabados[k].s0, z.s0) > TOL]
        tocam = [k for k in tocam if abs(acabados[k].t - z.t) < MESMA_LINHA] or tocam
        if not tocam and ks:
            meio = (z.s0 + z.s1) / 2.0
            tocam = [min(ks, key=lambda k: math.dist((acabados[k].t, (acabados[k].s0 + acabados[k].s1) / 2.0), (z.t, meio)))]
        for k in tocam:
            recebe.setdefault(k, []).append(z)
    return [replace(z, m=_maiores(z.m, [o.m for o in recebe[k]]), m_freq=_maiores(z.m_freq, [o.m_freq for o in recebe[k]])) if k in recebe else z
            for k, z in enumerate(acabados)]


__all__ = ["com_o_nome", "das_etapas", "envoltoria"]
