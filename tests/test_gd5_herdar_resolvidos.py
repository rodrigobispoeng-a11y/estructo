"""GD.5 (14/12/2026, «Gerar detalhamento» da OBRA-3): o resultado de um caso herdado da grelha sem o hiperestático de
protensão (`grelha.herdar_resolvidos`) leva o hash da grelha com o caso. Antes ficava o hash da antiga e a combinação
ELU1 (G + Q + hiperestático) era recusada («casos de snapshots diferentes não se superpõem»): no global da OBRA-3 as
lajes do 02-SUPERIOR e da 03-COBERTURA e a V320 saíam sem detalhe.

Oráculo: superposição dos efeitos (a combinação de casos lineares é a soma ponderada dos resultados de cada caso, só
válida quando todos são do mesmo modelo, NBR 6118:2023, 14.5.2); os valores herdados são os mesmos (mesma rigidez e
mesmas cargas), só o hash muda.
"""
from __future__ import annotations

import math

from estructo.analitico import combinacoes as cm
from estructo.analitico import grelha
from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl


def test_casos_herdados_combinam_com_o_hiperestatico():
    from tools.exemplo_3d import projeto_exemplo
    from estructo.vigas import processamento as vp
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes and any(len(v.pontos) == 2 for v in p.vigas))
    viga = max((v for v in pav.vigas if len(v.pontos) == 2), key=lambda v: math.dist(*v.pontos))
    (x0, y0), (x1, y1) = viga.pontos
    pav.protendido = True
    pav.rpus.append(pl.RegiaoProtensaoUniforme(nome="RPU V", pontos=[(x0, y0), (x1, y1)], largura=0.3,
                                               cordoalhas_por_cabo=2, numero_cabos=4))
    with grelha.mesas_guardadas():          # como no global: os casos sem o hiperestático vêm herdados
        g = vp.resolver_grelha(proj, ed, pav.id)
        assert hp.CASO in g.resultados
        assert {r.hash_snapshot for r in g.resultados.values()} == {g.snapshot.hash}
        elu = next(c for c in g.combinacoes if c.nome == "ELU1")
        assert hp.CASO in dict(elu.parcelas)
        cm.combinar(g.resultados, elu)      # antes: ValueError «casos de snapshots diferentes não se superpõem»
    g0 = vp.resolver_grelha(proj, ed, pav.id)                    # sem herdar: os mesmos valores
    for caso, r in g.resultados.items():
        assert r.deslocamentos == g0.resultados[caso].deslocamentos
