"""VI.10b3d (D-1663): o hiperestático de protensão das RPUs no pórtico, como o TQS.

Leitura do TQS (OBRA-3, só para a regra; os números não entram aqui): no FOR0004M.GRE e no FOR0001.POR o caso 5
«Hiperestático de protensão» tem o «ENGAST» (P·e) SÓ nas barras da viga sob a RPU (RPU lançada sobre a viga), com o
P·e da RPU inteira, igual na grelha e no pórtico; as lajes chegam pela transferência; as combinações do pórtico somam
0,86/0,64 × HIPER (γp 1,2/0,9 sobre o γf 1,4 do TQS).

Oráculos independentes (conta à mão no próprio teste):
- ajuste linear da curvatura livre numa barra longa: na barra biengastada sem carga o momento é linear, a + b·x, e
  θ(L) = w(L) = 0 dão ∫(a + b·x − M1)dx = 0 e ∫x·(a + b·x − M1)dx = 0 (método da área de momentos, Timoshenko e Gere,
  *Mechanics of Materials*): para M1 = −P·a·4ξ(1 − ξ) (parábola nula nas pontas) A = ∫M1(1 − ξ)dξ = −P·a/3 = B, logo
  M1i = 4A − 2B = −2P·a/3 = M1j (a média da parábola);
- viga contínua de 2 vãos L, cabo parabólico de flecha a em cada vão: carga equivalente w = 8P·a/L² para cima e
  momento no apoio central w·L²/8 = P·a, todo hiperestático (M1 = 0 no apoio) — com UMA barra por vão (como a viga
  do pórtico) o ajuste dá o mesmo P·a; com os valores dos nós (0 e 0) daria zero;
- combinações: NBR 6118:2023, 11.7.1 e tabela 11.1 (γp 1,2 desfavorável e 0,9 favorável).
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico.solver import nucleo as nu
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl

L_VAO, EI, P, A = 8.0, 1.0e5, 500.0, 0.06          # m, kN·m², kN, m


def _rpu_parabolica(largura=1.0, y=0.0):
    """RPU de 0 a 2L em y, com m1(s) = −P·a·4ξ(L − ξ)/L² em cada vão (largura 1 m: m1 por metro × 1 = P·e)."""
    s = [i * 0.05 for i in range(int(2 * L_VAO / 0.05) + 1)]
    m1 = [-P * A * 4 * (x % L_VAO) * (L_VAO - x % L_VAO) / L_VAO ** 2 if x < 2 * L_VAO - 1e-9 else 0.0 for x in s]
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, y), (2 * L_VAO, y)], largura=largura, hiperestatico_calculado=True)
    r.hiperestatico = {"s": s, "m1": m1}
    return r


def test_ajuste_linear_da_parabola_numa_barra_longa():
    r = _rpu_parabolica()
    mi, mj = hp.momentos_na_viga(r, (0.0, 0.0), (L_VAO, 0.0))
    assert mi == pytest.approx(-2 * P * A / 3, rel=1e-6) and mj == pytest.approx(-2 * P * A / 3, rel=1e-6)
    # m1 linear: o ajuste devolve os próprios valores dos nós (a barra curta da grelha, como o TQS)
    lin = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (10.0, 0.0)], largura=0.5, hiperestatico_calculado=True)
    lin.hiperestatico = {"s": [0.0, 10.0], "m1": [-10.0, 10.0]}
    assert hp.momentos_na_viga(lin, (2.0, 0.0), (4.0, 0.0)) == pytest.approx((-6.0 * 0.5, -2.0 * 0.5), rel=1e-9)


def test_continua_com_uma_barra_por_vao_da_p_a_no_apoio():
    r = _rpu_parabolica()
    nos = [(0.0, 0.0, 0.0), (L_VAO, 0.0, 0.0), (2 * L_VAO, 0.0, 0.0)]
    els = []
    for k in range(2):
        mi, mj = hp.momentos_na_viga(r, nos[k][:2], nos[k + 1][:2])
        els.append(nu.Elemento(k, k + 1, e=3.0e7, g=1.2e7, a=0.2, iy=EI / 3.0e7, iz=1.0, jt=1e-3,
                               v_ref=(0.0, 0.0, 1.0), engaste=(0.0, mi, 0.0), engaste_j=(0.0, mj, 0.0)))
    ativos = {i: (False, False, True, True, True, False) for i in range(3)}
    rest = {i: (False, False, True, True, False, False) for i in range(3)}
    res = nu.resolver(nu.Problema(nos, els, rest, {}, {}, ativos))
    assert -res.esforcos[0][10] == pytest.approx(P * A, rel=1e-4)        # wL²/8 = P·a no apoio central
    assert res.esforcos[0][4] == pytest.approx(0.0, abs=1e-6)            # nulo na ponta
    assert sum(v[2] for v in res.reacoes) == pytest.approx(0.0, abs=1e-6)  # autoequilibrado


def test_viga_leva_a_faixa_inteira_so_dentro_dela():
    r = _rpu_parabolica(largura=0.3, y=5.0)
    dentro = hp.momentos_na_viga(r, (0.0, 5.1), (L_VAO, 5.1))
    assert dentro == pytest.approx((-2 * P * A / 3 * 0.3,) * 2, rel=1e-6)
    assert hp.momentos_na_viga(r, (0.0, 5.2), (L_VAO, 5.2)) == (0.0, 0.0)      # eixo fora da faixa de 0,30 m
    assert hp.momentos_na_viga(r, (4.0, 1.0), (4.0, 9.0)) == (0.0, 0.0)        # perpendicular
    c30 = math.cos(math.radians(30.0))
    a, b = (4.0 - 2 * c30, 4.0), (4.0 + 2 * c30, 6.0)                         # 4 m a 30°, meio em (4; 5)
    mi, mj = hp.momentos_na_viga(r, a, b)
    assert mi != 0.0 and mj != 0.0 and abs(mi) <= P * A * 0.3 * c30


def test_gerador_de_combinacoes_ignora_o_caso_de_protensao():
    casos = ["PP", "Permanente", "Variável", ct.CasoAnalise(hp.CASO, "c", "hiperestático", hp.TIPO)]
    com, _ = cm.combinacoes(casos, cb.Coeficientes(1.4, 1.0, 1.4), (0.5, 0.4, 0.3))
    sem, _ = cm.combinacoes(casos[:3], cb.Coeficientes(1.4, 1.0, 1.4), (0.5, 0.4, 0.3))
    assert [(c.nome, c.parcelas) for c in com] == [(c.nome, c.parcelas) for c in sem]
    por = {c.nome: dict(c.parcelas) for c in hp.combinacoes_com_hiperestatico(com, 1.2, 0.9)}
    assert por["ELU1"][hp.CASO] == 1.2 and por["ELU1" + hp.FAVORAVEL][hp.CASO] == 0.9    # 0,86 e 0,64 do TQS × 1,4


# --- no edifício-exemplo: a RPU sobre uma viga ---------------------------------------------------------------------
@pytest.fixture(scope="module")
def sobre_viga():
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes and any(len(v.pontos) == 2 for v in p.vigas))
    viga = max((v for v in pav.vigas if len(v.pontos) == 2), key=lambda v: math.dist(*v.pontos))
    (x0, y0), (x1, y1) = viga.pontos
    rpu = pl.RegiaoProtensaoUniforme(nome="RPU V", pontos=[(x0, y0), (x1, y1)], largura=viga.b, cordoalhas_por_cabo=2,
                                     numero_cabos=4)
    pav.protendido = True
    pav.rpus.append(rpu)
    return proj, ed, pav, viga, rpu


def test_rpu_sobre_viga_vai_as_barras_da_viga_na_grelha(sobre_viga):
    from estructo.vigas import processamento as vp
    proj, ed, pav, viga, rpu = sobre_viga
    Lv = math.dist(*viga.pontos)
    rpu.hiperestatico = {"s": [0.0, Lv / 2, Lv], "m1": [0.0, -100.0, 0.0]}
    rpu.hiperestatico_calculado = True
    try:
        g = vp.resolver_grelha(proj, ed, pav.id)
        barras = {b.id: b for b in g.snapshot.barras}
        eng = [e for e in g.snapshot.engastamentos if e.caso == hp.CASO]
        assert eng and all(barras[e.barra_id].tipo == "grelha_viga"
                           and barras[e.barra_id].origem[0].elemento_id == viga.id for e in eng)
    finally:
        rpu.hiperestatico, rpu.hiperestatico_calculado = {}, False


def test_portico_com_o_hiperestatico_calculado_no_processamento(sobre_viga):
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, pav, viga, rpu = sobre_viga
    snap, res, combs, avisos = pm.portico_resolvido(proj, ed, extras=False)
    assert not rpu.hiperestatico_calculado and not rpu.hiperestatico       # o modelo não muda
    assert any(c.id == hp.CASO for c in snap.casos)
    barras = {b.id: b for b in snap.barras}
    eng = [e for e in snap.engastamentos if e.caso == hp.CASO]
    assert eng and all(barras[e.barra_id].tipo == "portico" and barras[e.barra_id].origem[0].elemento_id == viga.id
                       for e in eng)
    por = {c.nome: dict(c.parcelas) for c in combs}
    assert por["ELU1"][hp.CASO] == pytest.approx(1.2) and por["ELU1" + hp.FAVORAVEL][hp.CASO] == pytest.approx(0.9)
    # autoequilibrado: as reações verticais do caso somam zero; a viga tem momento
    r = res[hp.CASO]
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(0.0, abs=1e-3)
    assert max(abs(r.esforcos[e.barra_id][4]) + abs(r.esforcos[e.barra_id][10]) for e in eng) > 1.0
    # com o critério desligado, o pórtico fica sem o caso
    from estructo.modelo import Criterio
    proj2 = type(proj)(**{**vars(proj), "criterios": [*proj.criterios,
                                                      Criterio(hp.CRITERIO_PORTICO, "Não", "edifício", ed.id)]})
    snap2, _r, combs2, _a = pm.portico_resolvido(proj2, ed, extras=False)
    assert all(c.id != hp.CASO for c in snap2.casos) and all(hp.CASO not in dict(c.parcelas) for c in combs2)


def test_no_modelo_iv_so_a_rpu_de_viga_leva_o_engast_ao_portico(sobre_viga):
    """D-2992. Oráculo: o FOR0001.POR da OBRA-8 (TQS V26, só leitura): caso «Hiperestático de protensão» com 35 barras no
    «ENGAST», todas da V851 e da V852 (0,25 m, RPUs de 0,25 m); nenhuma sob as 74 RPUs de laje (0,47 a 7,32 m) que passam
    sobre outras vigas. No Modelo VI as lajes estão no pórtico e a faixa inteira continua nele (D-2533)."""
    from dataclasses import replace

    from estructo.analitico import cargas, portico
    proj, ed, pav, viga, rpu = sobre_viga
    Lv = math.dist(*viga.pontos)
    dados = {"s": [0.0, Lv / 2, Lv], "m1": [0.0, -100.0, 0.0]}
    base = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    original = list(pav.rpus)
    try:
        for largura, na_viga in ((viga.b, True), (viga.b + 1.0, False)):
            pav.rpus[:] = [replace(rpu, largura=largura, hiperestatico=dados, hiperestatico_calculado=True)]
            snap = hp.portico_com_hiperestatico(proj, ed, base)
            assert any(c.id == hp.CASO for c in snap.casos)      # o caso existe: a ação das lajes chega pela grelha
            assert bool(snap.engastamentos) is na_viga
    finally:
        pav.rpus[:] = original


@pytest.mark.parametrize("alinhamento, excentricidade, eixo_y", [
    ("Eixo", 0.0, 0.0), ("Eixo", 0.15, None), ("Face superior", 0.0, None), ("Face inferior", 0.05, None)])
def test_rpu_no_eixo_da_viga_e_de_viga_com_qualquer_alinhamento(alinhamento, excentricidade, eixo_y):
    """D-2992: a comparação é entre os eixos (faixa da RPU × viga analítica), não entre as linhas desenhadas."""
    from types import SimpleNamespace

    from estructo.analitico.portico import _eixo_analitico
    v = SimpleNamespace(b=0.20, pontos=[(0.0, 0.0), (14.0, 0.0)], alinhamento=alinhamento, excentricidade=excentricidade)
    eixo = _eixo_analitico(v.pontos, v.b, alinhamento, excentricidade)
    if eixo_y is not None:
        assert eixo[0][1] == eixo_y
    pav = SimpleNamespace(vigas=[v])
    assert hp.rpu_de_viga(pav, pl.RegiaoProtensaoUniforme(pontos=eixo, largura=0.20))
    fora = [(x, y + 0.11) for x, y in eixo]                    # a mais de b/2 do eixo
    assert not hp.rpu_de_viga(pav, pl.RegiaoProtensaoUniforme(pontos=fora, largura=0.20))
    assert not hp.rpu_de_viga(pav, pl.RegiaoProtensaoUniforme(pontos=eixo, largura=0.47))
