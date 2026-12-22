"""RR.42 (17/12/2026): no Modelo VI, o nó de laje que o pórtico ganha da grelha só com barras colineares sem torção
(nervurada da OBRA-7: 13 nós na face da viga só com a barra da malha em Y, fJ = 0) fica com o giro em torno das barras
preso, como a grelha já faz (`grelha._Gerador.giros_sem_rigidez`); sem isso o pórtico acusava mecanismo.

Oráculo (estática, corpo livre; Beer e Johnston, *Estática*, 9.ª ed., 4.1): uma barra com a ponta livre e sem carga não
leva esforço nenhum, então o pórtico com ela pendurada num nó dá os mesmos deslocamentos e reações do pórtico sem ela.
"""
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import modelo_vi
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from test_modelo_vi_montagem import _com_cargas, _montado, _no_em


def _pendurar(vi, eixo="y", fj=0.0):
    """Barra de laje de 0,5 m, sem torção, do nó de laje em (1,5; 1,5; 3) a um nó novo só com ela."""
    base = vi.no(next(b.no_i for b in vi.barras if b.tipo == "grelha_laje"))
    laje = next(b for b in vi.barras if b.tipo == "grelha_laje")
    dx, dy = (0.0, 0.5) if eixo == "y" else (0.5, 0.0)
    novo = ct.NoAnalitico("Npendurado", base.x + dx, base.y + dy, base.z, (True,) * 6, "1", base.planta_id, 1,
                          base.origem)
    mods = tuple((c, (m[0], m[1], m[2], fj)) for c, m in laje.modificadores)
    b = replace(laje, id="Bpendurada", no_i=base.id, no_j=novo.id, v_ref=(0.0, 0.0, 1.0), modificadores=mods)
    return base, novo, b


def test_giro_preso_so_no_no_novo_e_no_eixo_das_barras():
    _proj, _ed, _piso, _p3, _s, vi = _montado()
    nos = {n.id: n for n in vi.nos}
    for eixo, preso in (("y", 4), ("x", 3)):
        base, novo, b = _pendurar(vi, eixo)
        todos = {**nos, novo.id: novo}
        saida = modelo_vi._giros_sem_rigidez(todos, (*vi.barras, b), vi.vinculos, {novo.id, base.id})
        assert set(saida) == {novo.id}                              # o nó de laje com outras barras fica como está
        assert saida[novo.id] == tuple(k != preso for k in range(6))
    base, novo, b = _pendurar(vi, "y", fj=0.15)                     # com torção: nada muda
    assert modelo_vi._giros_sem_rigidez({**nos, novo.id: novo}, (*vi.barras, b), vi.vinculos, {novo.id}) == {}


def test_barra_pendurada_sem_torcao_nao_muda_o_portico():
    _proj, _ed, _piso, _p3, _s, vi = _montado()
    base, novo, b = _pendurar(vi)
    com = ct.com_hash(replace(vi, nos=(*vi.nos, novo), barras=(*vi.barras, b)))
    topo = _no_em(vi, 3.0, 3.0, 6.0)
    canto = _no_em(vi, 0.0, 0.0, 3.0)
    cargas = [(topo, (0.0, 0.0, -100.0)), (canto, (7.0, -3.0, 0.0)), (base.id, (0.0, 0.0, -20.0))]
    with pytest.raises(nu.Mecanismo):
        ss.resolver_snapshot(_com_cargas(com, cargas), "T")
    nos = {n.id: n for n in com.nos}
    ativos = modelo_vi._giros_sem_rigidez(nos, com.barras, com.vinculos, {novo.id})
    preso = ct.com_hash(replace(com, nos=tuple(replace(n, gl_ativos=ativos.get(n.id, n.gl_ativos)) for n in com.nos)))
    r = ss.resolver_snapshot(_com_cargas(preso, cargas), "T")
    r0 = ss.resolver_snapshot(_com_cargas(vi, cargas), "T")
    for n in vi.nos:
        assert r.deslocamentos[n.id] == pytest.approx(r0.deslocamentos[n.id], rel=1e-7, abs=1e-10)   # outra ordem dos GL na fatoração (escala ~1e-3 m)
    for k, v in r0.reacoes.items():
        assert r.reacoes[k] == pytest.approx(v, rel=1e-7, abs=1e-9)
