"""VI.10b4b (C5, D-1840): a envoltória dos pilares leva o hiperestático de protensão também nos casos VTN, como o TQS.

Leitura do TQS (OBRA-3 R02, só para a regra; os números ficam na pasta privada): no PARTEPL.LST do TQS-Pilar as
combinações de cada lance são quatro, «PP+PERM+0.86HIPER+ACID», «PP+PERM+0.64HIPER+ACID» (pórtico principal) e
«PP_V+PERM_V+0.86HIPER+ACID_V», «PP_V+PERM_V+0.64HIPER+ACID_V» (casos VTN), com γf 1,4 do TQS-Pilar; os esforços
característicos do lance batem com a soma dos casos do FOR0001.RSX (VTN + 0,86/0,64 × caso 5 «Hiperestático de
protensão»). É o γp 1,2/0,9 da NBR 6118:2023, 11.7.1 e tabela 11.1, somado também ao VTN.

Oráculo independente (conta à mão no próprio teste): superposição linear dos casos. Em cada estação do lance, a
combinação «(hiperestático favorável) (VTN)» menos a «(VTN)» de mesmo nome vale (0,9 − 1,2)·E_hip, com E_hip o esforço
do caso do hiperestático resolvido no VTN; e as duas existem para cada ELU.
"""
from __future__ import annotations

import math

import pytest

from estructo.fundacoes.blocos.cargas import ELU
from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl


@pytest.fixture(scope="module")
def portico_com_rpu():
    from estructo.aplicacoes import pilares_do_modelo as pm
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes and any(len(v.pontos) == 2 for v in p.vigas))
    viga = max((v for v in pav.vigas if len(v.pontos) == 2), key=lambda v: math.dist(*v.pontos))
    (x0, y0), (x1, y1) = viga.pontos
    pav.protendido = True
    pav.rpus.append(pl.RegiaoProtensaoUniforme(nome="RPU V", pontos=[(x0, y0), (x1, y1)], largura=0.3,
                                               cordoalhas_por_cabo=2, numero_cabos=4))
    return proj, ed, pm.portico_resolvido(proj, ed)


def test_vtn_leva_o_hiperestatico_com_gama_p(portico_com_rpu):
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, portico = portico_com_rpu
    snap, res, combs, _av = portico
    assert any(c.id == hp.CASO for c in snap.casos)
    assert portico.vtn is not None                       # o exemplo tem pilar que nasce em viga (D-1054)
    s2, r2 = portico.vtn
    assert hp.CASO in r2
    elu = [c for c in combs if c.finalidade == ELU]
    avisos = []
    vtn = pm.esforcos_do_vtn(portico.vtn, combs, {}, avisos)
    assert not avisos
    nomes = {e.combinacao for e in vtn}
    base = [c.nome for c in elu if not c.nome.endswith(hp.FAVORAVEL)]
    assert base and all(f"{n} (VTN)" in nomes and f"{n}{hp.FAVORAVEL} (VTN)" in nomes for n in base)
    # superposição: favorável − desfavorável = (0,9 − 1,2) × hiperestático resolvido no VTN
    from estructo.analitico import combinacoes as cm
    so_hip = cm.esforcos_de_pilares(s2, r2, [cm.CombinacaoAnalise("H", ELU, ((hp.CASO, 1.0),), "teste")], {})
    hip = {(e.pilar, e.lance, e.estacao, round(e.cota, 6)): e for e in so_hip}
    por = {(e.pilar, e.lance, e.estacao, round(e.cota, 6), e.combinacao): e for e in vtn}
    n = 0
    for (p, la, est, z, comb), e in por.items():
        if not comb.endswith(" (VTN)") or comb.endswith(hp.FAVORAVEL + " (VTN)"):
            continue
        f = por.get((p, la, est, z, comb.replace(" (VTN)", hp.FAVORAVEL + " (VTN)")))
        h = hip.get((p, la, est, z))
        if f is None or h is None:
            continue
        for k in ("N", "Mx", "My"):
            assert getattr(f, k) - getattr(e, k) == pytest.approx((0.9 - 1.2) * getattr(h, k), abs=1e-6)
        n += 1
    assert n > 0
    assert max(abs(h.Mx) + abs(h.My) + abs(h.N) for h in hip.values()) > 1e-3     # o caso chega aos pilares
