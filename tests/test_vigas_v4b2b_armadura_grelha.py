"""V.4b2b: armadura real da viga (V.6) nas barras da grelha não linear (S.4c, `ArmaduraBarra`).

Oráculo à mão: na biapoiada de 6 m com 4 φ12,5 no meio (2 corridas e 2 cortadas), o trecho de barra da grelha todo
dentro das cortadas recebe 4·A1; o que pega a ponta de uma cortada recebe a menor, 2·A1 (a favor da segurança);
c = cobrimento + φt + φ/2 = 2,5 + 0,5 + 0,625 cm numa camada. Em cima só há porta-estribos (fora do MRd): As = 0.
Na grelha de 4 m do S.4c (4 barras de 1 m), as cortadas vão de ponta a ponta (o corte com aℓ + ℓb passa dos
apoios): as quatro barras recebem 4·A1, e a flecha fica menor que a da mesma grelha com só 2·A1 (menos aço, menor
rigidez de Branson, 17.3.2.1.1).
"""
from __future__ import annotations

import dataclasses

import pytest

from estructo.analitico import els_grelha as eg
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas import leitura as lt
from estructo.vigas import servico as sv
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from test_els_grelha_s4c import _proj
from test_solver_snapshot import _grelha_v1
from tests.test_vigas_v4b_servico import QP
from tests.test_vigas_v6_armacao import A1, _biapoiada, _par, _viga

C_CG = (2.5 + 0.5 + 1.25 / 2) / 100                     # m


def _armada(q=37.5, L=4.0):
    res = dm.dimensionar_viga(_viga([0.0, L]), EsforcoViga("V1", DIGITADO, (_biapoiada(q, L),)), _par())
    return res, am.armar_viga(res)


def test_trecho_pega_a_menor_armadura_principal():
    res, arm = _armada(q=16.7, L=6.0)                        # Md ≈ 75 kN·m: 4 φ12,5
    cort = [b for b in arm.barras if b.face == am.INFERIOR and "cortado" in b.descricao]
    assert len(cort) == 1 and cort[0].qtd == 2
    a, b = cort[0].s0, cort[0].s1
    assert 0.0 < a < 1.5 and 4.5 < b < 6.0                  # as cortadas começam no 1º trecho e acabam no 4º
    for sa, sb in ((0.0, 1.5), (1.5, 3.0), (3.0, 4.5), (4.5, 6.0)):
        n = 4 if a <= sa and b >= sb else 2
        r = sv.armadura_no_trecho(arm, res, sa, sb)
        assert r.as_inf == pytest.approx(n * A1 / 1e4, rel=1e-12)
        assert r.c_inf == pytest.approx(C_CG, rel=1e-12)
        assert r.as_sup == 0.0 and r.c_sup == 0.0


def test_grelha_com_a_armadura_real():
    proj, ed = _proj()
    snap = _grelha_v1(q=50.0)
    vid = next(o.elemento_id for b in snap.barras if b.tipo == "grelha_viga" for o in b.origem if o.papel == "barra")
    res, arm = _armada()
    armaduras = sv.armaduras_da_grelha(snap, vid, arm, res)
    barras = lt.barras_da_viga(snap, vid)
    assert set(armaduras) == {b.id for b in barras} and len(barras) == 4
    assert [round(armaduras[b.id].as_inf / (A1 / 1e4)) for b in barras] == [4, 4, 4, 4]
    r = eg.resolver(snap, QP, proj, ed, armaduras)
    assert not any(a.startswith("S4C-ARMADURA-MINIMA") for a in r.avisos)
    for k in armaduras:
        assert armaduras[k] == sv.armadura_no_trecho(arm, res, *sorted(lt._origem(
            next(b for b in barras if b.id == k), vid).intervalo))
    meia = {k: eg.ArmaduraBarra(2 * A1 / 1e4, 0.0, C_CG, 0.0) for k in armaduras}
    r2 = eg.resolver(snap, QP, proj, ed, meia)
    w = sv.deformada_da_viga(r, vid, divisoes=4).valor(2.0)
    w2 = sv.deformada_da_viga(r2, vid, divisoes=4).valor(2.0)
    assert w2 > w > 0


def test_vazio_entre_barras_dentro_do_trecho():
    """As 2 cortadas da biapoiada de 6 m partidas em [a; 2,2] e [2,6; b]: no trecho [1,5; 4,5], entre 2,2 e 2,6 só
    passam as 2 corridas, e nenhuma ponta do trecho nem o meio (3,0) cai no vazio: a menor é 2·A1, não 4·A1."""
    res, arm = _armada(q=16.7, L=6.0)
    [cort] = [b for b in arm.barras if b.face == am.INFERIOR and "cortado" in b.descricao]
    partes = [dataclasses.replace(cort, s1=2.2), dataclasses.replace(cort, s0=2.6)]
    arm.barras = [b for b in arm.barras if b is not cort] + partes
    assert am._n_barras(arm.barras, am.INFERIOR, 2.4) == 2 and am._n_barras(arm.barras, am.INFERIOR, 3.0) == 4
    r = sv.armadura_no_trecho(arm, res, 1.5, 4.5)
    assert r.as_inf == pytest.approx(2 * A1 / 1e4, rel=1e-12)
