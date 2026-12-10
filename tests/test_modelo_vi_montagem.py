"""VI.2a (ADR-0016): barras de laje da grelha dentro do pórtico (Modelo VI do TQS).

Caso: o mesmo da IP.2 (`test_pilar_nasce_laje_ip2._caso`): quadrado 6 × 6 m com vigas de borda e a laje L1 no Piso 1,
P3 nascendo na laje em (3; 3) e indo à cobertura.

Oráculos independentes:
1. Equilíbrio (corpo livre do edifício, Beer e Johnston, *Estática*, 9.ª ed., 4.1): Σ reações = − Σ cargas, nas
   três direções, com a carga do P3 descendo só pela laje (sem a mola da IP.2).
2. Cinemática do elo rígido (MGZ, *Matrix Structural Analysis*, 2.ª ed., cap. 9): o nó de laje ligado à base do P3
   tem u = u_base + θ_base × d.
3. Divisão de barra de Euler-Bernoulli sem carga no vão é exata (as funções de Hermite representam a solução): o pórtico
   com a viga dividida dá os mesmos deslocamentos do pórtico sem dividir.
"""
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import grelha, modelo_vi, portico
from estructo.analitico.solver import snapshot as ss
from test_pilar_nasce_laje_ip2 import _caso


def _com_cargas(snap, cargas):
    nod = tuple(ct.CargaNodal(f"C{k}", "T", no, f, (0.0, 0.0, 0.0), ()) for k, (no, f) in enumerate(cargas))
    return replace(snap, casos=(ct.CasoAnalise("T", "ELU_vertical"),), cargas_nodais=nod, cargas=(),
                   cargas_concentradas=())


def _no_em(s, x, y, z):
    return next(n.id for n in s.nos if abs(n.x - x) < 1e-6 and abs(n.y - y) < 1e-6 and abs(n.z - z) < 1e-6)


def _montado():
    proj, ed, piso, cob, p3 = _caso()
    s = portico.gerar(proj, ed)
    return proj, ed, piso, p3, s, modelo_vi.incorporar_lajes(proj, ed, s)


def test_lajes_entram_no_portico_e_a_ip2_sai():
    proj, ed, piso, p3, s, vi = _montado()
    g = grelha.gerar(proj, ed, piso.id)
    assert vi.erros == []
    assert sum(b.tipo == "grelha_laje" for b in vi.barras) == sum(b.tipo == "grelha_laje" for b in g.barras)
    assert not any(o.motivo == "faixa_laje_pilar_solto" for b in vi.barras for o in b.origem)
    assert not any(o.elemento_id == p3.id and o.motivo == "base_pilar" for v in vi.vinculos for o in v.origem)
    # as vigas do Piso 1 ficam divididas nos nós da laje
    ids = {v.id for v in piso.vigas}
    n_antes = sum(b.tipo == "portico" and b.origem[0].elemento_id in ids for b in s.barras)
    n_depois = sum(b.tipo == "portico" and b.origem[0].elemento_id in ids for b in vi.barras)
    assert n_depois > 2 * n_antes
    # todo nó com 6 GL; barras de laje com a redução da análise global nos conjuntos ELU
    assert all(n.gl_ativos == (True,) * 6 for n in vi.nos)
    laje = next(b for b in vi.barras if b.tipo == "grelha_laje")
    mods = dict(laje.modificadores)
    assert mods["ELU_vertical"][1] == pytest.approx(0.3 * mods["ELS"][1])


def test_equilibrio_com_a_carga_do_p3_pela_laje():
    _proj, _ed, _piso, _p3, _s, vi = _montado()
    topo = _no_em(vi, 3.0, 3.0, 6.0)
    canto = _no_em(vi, 0.0, 0.0, 3.0)
    snap = _com_cargas(vi, [(topo, (0.0, 0.0, -100.0)), (canto, (7.0, -3.0, 0.0))])
    r = ss.resolver_snapshot(snap, "T")
    soma = np.sum([v[:3] for v in r.reacoes.values()], axis=0)
    assert soma == pytest.approx([-7.0, 3.0, 100.0], abs=1e-6)
    assert r.deslocamentos[topo][2] < 0.0


def test_no_de_laje_segue_a_base_do_p3_como_corpo_rigido():
    _proj, _ed, _piso, p3, _s, vi = _montado()
    topo = _no_em(vi, 3.0, 3.0, 6.0)
    r = ss.resolver_snapshot(_com_cargas(vi, [(topo, (0.0, 0.0, -100.0))]), "T")
    elos = [b for b in vi.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "vi_base_nasce_laje"]
    assert elos
    base = _no_em(vi, 3.0, 3.0, 3.0)
    ub = np.array(r.deslocamentos[base])
    for b in elos:
        outro = b.no_j if b.no_i == base else b.no_i
        d = np.subtract(*[(vi.no(n).x, vi.no(n).y, vi.no(n).z) for n in (outro, base)])
        esperado = ub[:3] + np.cross(ub[3:], d)
        assert np.array(r.deslocamentos[outro][:3]) == pytest.approx(esperado, abs=1e-12)


def test_dividir_a_viga_nao_muda_o_portico():
    proj, ed, piso, _p3, s, _vi = _montado()
    m = modelo_vi._Montagem(s, 0.3)
    v1 = piso.vigas[0]
    b = next(b for b in s.barras if b.tipo == "portico" and b.origem[0].elemento_id == v1.id)
    pi_, pj = m.ponta(b.no_i, b.offset_i), m.ponta(b.no_j, b.offset_j)
    for k, t in enumerate((0.3, 0.7)):
        g = ct.NoAnalitico(f"G{k}", pi_[0] + t * (pj[0] - pi_[0]), pi_[1] + t * (pj[1] - pi_[1]), 3.0,
                           (True,) * 6, "1", piso.id, 1, ())
        assert m.no_na_viga(g, v1.id, "teste") is not None
    m.dividir_vigas()
    dividido = ct.com_hash(replace(s, nos=tuple(m.nos.values()), barras=tuple(m.barras),
                                   offsets=tuple(m.offsets.values())))
    assert len(dividido.barras) == len(s.barras) + 2
    canto = _no_em(s, 0.0, 0.0, 3.0)
    meio = _no_em(s, 6.0, 3.0, 3.0)
    cargas = [(canto, (5.0, 2.0, -40.0)), (meio, (0.0, 0.0, -25.0))]
    r0 = ss.resolver_snapshot(_com_cargas(s, cargas), "T")
    r1 = ss.resolver_snapshot(_com_cargas(dividido, cargas), "T")
    # tolerância: o contrato arredonda coordenadas e offsets a `ct.CASAS` casas (1e-9 m), o que basta para 1e-7 relativo
    for n in s.nos:
        assert r1.deslocamentos[n.id] == pytest.approx(r0.deslocamentos[n.id], rel=1e-6, abs=1e-12)
