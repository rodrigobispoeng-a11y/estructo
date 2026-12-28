"""VI.11l (26/12/2026): as causas achadas nos edifícios EST-OP-LAJES-C50 e EST-SONDA-ESCADA-R2, processados do zero no TQS V26.8 (Modelo VI).

Oráculos: números lidos nos superelementos do TQS (FOR0006MSE.GRE da Cobertura do C50 e FOR0004MSE.GRE do Tipo da sonda) e a conta à mão deles.
Os arquivos ficam no material privado; aqui os dois edifícios são montados pelos geradores do repositório, sem o TQS.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import escadas_no_portico as ep
from estructo.analitico import portico
from estructo.analitico import transferencia as tr
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _de_tipo, _gerar, _pontos
from tools.obra_padrao_lajes_c50_tqs import projeto_lajes_c50
from tools.sonda_escada_tqs import projeto as projeto_sonda


@pytest.fixture(scope="module")
def cobertura():
    proj = projeto_lajes_c50()
    ed = proj.edificios[0]
    s = _gerar(proj, ed, next(p for p in ed.pavimentos if p.nome == "Cobertura"))
    assert s.erros == []
    return s


def test_ligacao_da_nervura_com_o_pilar_leva_so_a_alma(cobertura):
    """D-3940: a nervura x = 8,062 chega à face do P2 (y = 0,125) e o G11 dela tem b = 0,1605 (a alma média), d = 0,25 e L = 3,00:
    k_z = b · d / L / 4 = 0,1605 · 0,25 / 3 / 4 = 0,00334375 m. Com a meia-faixa da D-2054 o b ia a 0,385."""
    nos = {n.id: n for n in cobertura.nos}
    molas = [v.mola_regra for v in cobertura.vinculos if v.mola_regra is not None and "G11" in v.mola_regra.regra
             and (nos[v.no].x, nos[v.no].y) == pytest.approx((8.062, 0.125), abs=1e-3)]
    assert len(molas) == 1
    assert {(a, b): c for a, b, c in molas[0].coeficientes}[("UZ", "UZ")] == pytest.approx(0.1605 * 0.25 / 3.0 / 4.0, rel=1e-3)


def _linhas(s, eixo, a, b):
    """{linha: [(início, fim, "célula" ou "capitel")]} das barras paralelas a `eixo` entre `a` e `b`; só as que não são nervura em T."""
    secoes, saida = {x.id: x for x in s.secoes}, {}
    for barra in _de_tipo(s, "grelha_laje"):
        p, q = _pontos(s, barra)
        k = 0 if eixo == "x" else 1
        secao = secoes[barra.secao_id]
        if abs(p[1 - k] - q[1 - k]) > 1e-6 or secao.forma != "Retangular" or not (a <= min(p[k], q[k]) and max(p[k], q[k]) <= b):
            continue
        capitel = dict(barra.modificadores).get("grelha", (1, 1))[1] < 0.99
        tipo = "capitel" if capitel else f"célula {dict(secao.dimensoes)['b']:.3f}"
        saida.setdefault(round(p[1 - k], 3), []).append((round(min(p[k], q[k]), 3), round(max(p[k], q[k]), 3), tipo))
    return {k: sorted(v) for k, v in saida.items()}


def test_fileira_de_entrada_fora_do_capitel_com_a_face_perto_da_nervura(cobertura):
    """D-3941: capitéis do P6 e do P7. A face y = 4,80 entra 4,8 cm na célula 4,752–5,201: menos que a distância mínima dos nós (5 cm), e a
    fileira não é capitel nas linhas dos centros (seção 0,449 até y = 5,201 no .GRE). O mesmo em x, no P7 (face 11,80 na célula 11,799–12,248)."""
    em_y = _linhas(cobertura, "y", 4.6, 5.6)
    for x in (12.024, 12.633, 13.243, 13.852, 7.148):
        assert [(b, t) for _a, b, t in em_y[x] if t.startswith("célula")][-1] == (pytest.approx(5.201, abs=2e-3), "célula 0.449")
        assert em_y[x][0][0] == pytest.approx(4.671, abs=2e-3) and em_y[x][-1][2] == "capitel"
    em_x = _linhas(cobertura, "x", 11.6, 12.7)
    do_centro = [v for v in em_x.values() if v[0][2] == "célula 0.449" and v[-1][2] == "capitel"]
    assert len(do_centro) >= 4
    for v in do_centro:
        assert [b for _a, b, t in v if t == "célula 0.449"][-1] == pytest.approx(12.248, abs=2e-3)


def _sonda(*criterios):
    proj = projeto_sonda()
    ed = proj.edificios[0]
    proj.criterios += [Criterio(c, v, "edifício", ed.id) for c, v in criterios]
    s = tr.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)), isolar=False).portico
    assert s.erros == []
    return s


@pytest.fixture(scope="module")
def sonda():
    return _sonda()


def test_mola_do_ultimo_pavimento_repetido_e_a_do_tipo(sonda):
    """D-3942: o Tipo repete em 6,80 e 10,20 e o pilar de 30 × 30 morre em 10,20. O superelemento é um só, com
    I = 0,75 · Leqv · Capo³ / 12 · 2 / h nos dois andares: 2,813·10⁻⁴ m⁴ no FOR0004MSE.GRE. Com Σ = 1/h o último teria a metade."""
    nos = {n.id: n for n in sonda.nos}
    valores = {6.8: set(), 10.2: set()}
    for b in sonda.barras:
        for n, mola in ((b.no_i, b.mola_i), (b.no_j, b.mola_j)):
            z = round(nos[n].z, 3)
            if mola is not None and z in valores and (round(nos[n].x, 3), round(nos[n].y, 3)) == (10.0, 0.0):
                valores[z].add(round(mola.inercia, 7))
    assert valores == {6.8: {2.813e-4}, 10.2: {2.813e-4}}


def test_faixa_da_borda_segue_o_canto_preso():
    """D-3943 com a D-3877: com a faixa da borda ligada, a do E21 vai do nó do P5 (10; 0) na viga ao canto desenhado (10,1; 2,60) no patamar, pelas pontas
    das transversais. Nenhum nó dela fica fora da malha, e o pórtico resolve; a soma das reações é a mesma de sem a faixa."""
    somas = []
    for faixa in (2, 0):
        s = _sonda(("portico_vi_escadas_faixa_da_borda", faixa))
        bordas = list(_da_escada(s, ep.MOTIVO_BORDA))
        assert bool(bordas) == (faixa == 2)
        da_malha = {tuple(round(v, 4) for v in q) for _b, *pq in _da_escada(s) for q in pq}
        for _b, *pq in bordas:
            for q in pq:
                if 9.9 < q[0] < 13.1 and 0.2 < q[1] < 2.5 and q[2] > 5.2:
                    assert tuple(round(v, 4) for v in q) in da_malha
        if faixa == 2:
            esquerda = [q for _b, *pq in bordas for q in pq if 9.9 < q[0] < 10.2 and q[2] > 5.2 and 0.2 < q[1] < 2.5]
            assert esquerda and all(q[0] == pytest.approx(10.0 + 0.1 * q[1] / 2.60, abs=2e-3) for q in esquerda)
        somas.append(sum(v[2] for v in ss.resolver_snapshot(s, "PP").reacoes.values()))
    assert somas[0] == pytest.approx(somas[1], rel=1e-6)


def _da_escada(s, titulo=ep.MOTIVO):
    nos = {n.id: n for n in s.nos}
    for b in s.barras:
        if b.origem and b.origem[0].motivo == titulo:
            p, q = nos[b.no_i], nos[b.no_j]
            yield b, (p.x, p.y, p.z), (q.x, q.y, q.z)


def test_canto_do_lance_vai_ao_no_do_pilar(sonda):
    """D-3943: E21, de 2,80 m entre os pilares P5 (10; 0) e P6 (13; 0), com o topo na viga y = 0 na cota 6,80. O contorno do TQS sai dos nós
    dos pilares, e as linhas x = 10,15 e 12,95 acabam na face y = 0,15, articuladas (000010), e descem rígidas pela inclinação até (y 0,0375),
    onde fica a ligação com o nó do pilar. No FOR0004MSE.GRE: nó (10,15; 0,15; −0,098) e nó (10,15; 0,0375; −0,0245) da cota do Tipo."""
    sobe = 1.70 / 2.60
    ligacoes = {(round(p[0], 3), round(p[1], 4), round(p[2], 4)): q for _b, p, q in _da_escada(sonda, "vi_laje_pilar_p1")
                if 6.5 < p[2] < 6.8 and 9.9 < p[0] < 13.1}
    z = 6.80 - 0.0375 * sobe
    assert {k[:2] for k in ligacoes} == {(10.15, 0.0375), (12.95, 0.0375)}
    assert all(k[2] == pytest.approx(z, abs=1e-3) for k in ligacoes)
    assert {tuple(round(v, 3) for v in q) for q in ligacoes.values()} == {(10.0, 0.0, 6.8), (13.0, 0.0, 6.8)}
    na_face = [(b, p, q) for b, p, q in _da_escada(sonda) if 6.5 < min(p[2], q[2]) and max(p[2], q[2]) < 6.8 and abs(min(p[1], q[1]) - 0.15) < 1e-6
               and abs(p[0] - q[0]) < 1e-6 and 9.9 < p[0] < 13.1]
    assert sorted(round(p[0], 3) for _b, p, _q in na_face) == [10.15, 12.95]
    for b, p, q in na_face:
        assert (b.liberacoes_i if p[1] < q[1] else b.liberacoes_j)[4]
        assert min((p, q), key=lambda v: v[1])[2] == pytest.approx(6.80 - 0.15 * sobe, abs=1e-3)
    sem = _sonda(("portico_vi_escadas_canto_no_pilar", 0))
    assert not [p for _b, p, _q in _da_escada(sem, "vi_laje_pilar_p1") if p[1] == pytest.approx(0.0375) and 6.5 < p[2] < 6.8 and 9.9 < p[0] < 13.1]


def test_rigidez_do_lance_no_plano_dele(sonda):
    """D-3879: seções 6 e 8 do FOR0004MSE.GRE (C30, malha 0,35, h 0,15): A = 0,00525 m²; no plano, I = 0,15 · 0,35³ / 12 = 5,359·10⁻⁴ nas
    longitudinais e 0,15 · (0,35 / cos α)³ / 12 = 9,141·10⁻⁴ nas transversais, tg α = 1,70 / 2,60. As transversais giram com o lance: no RSX, o peso vertical
    delas dá M_z / M_y = tg α nos eixos locais (0,0024 / 0,0036)."""
    secoes = {x.id: x for x in sonda.secoes}
    r = math.hypot(2.60, 1.70)
    vistas = {"longa": 0, "transversal": 0}
    for b, p, q in _da_escada(sonda):
        if b.largura_tributaria != pytest.approx(0.35):
            continue
        s, m = secoes[b.secao_id], dict(b.modificadores)["ELU_vertical"]
        transversal = abs(p[1] - q[1]) < 1e-6
        vistas["transversal" if transversal else "longa"] += 1
        assert s.area * m[0] == pytest.approx(0.00525, rel=1e-3)
        assert s.iz * m[2] == pytest.approx(9.141e-4 if transversal else 5.359e-4, rel=1e-3)
        if transversal:
            assert (abs(b.v_ref[1]), b.v_ref[2]) == pytest.approx((1.70 / r, 2.60 / r))
            assert b.v_ref[0] == pytest.approx(0.0)
            # a normal do plano do lance é perpendicular à linha de subida
            sobe = 1.70 / 2.60 if b.v_ref[1] < 0 else -1.70 / 2.60
            assert b.v_ref[1] * 2.60 + b.v_ref[2] * sobe * 2.60 == pytest.approx(0.0, abs=1e-9)
        else:
            assert b.v_ref == (0.0, 0.0, 1.0)
    assert min(vistas.values()) > 20


def test_patamar_leva_a_area_do_lance_e_as_outras_lajes_nao(sonda):
    """D-3879: os patamares ficam no piso auxiliar (cota 5,10), apoiados em vigas: área 0,00525 nas barras de 0,35 × 0,15 e a inércia de sempre. Com o
    critério em 0 a área é a inteira, 0,0525, como na quarta célula (x de 30 a 33), que não tem lance: ali o Estructo não sabe que a laje é patamar."""
    for s, area in ((sonda, 0.00525), (_sonda(("portico_vi_escadas_inercia_no_plano", 0)), 0.0525)):
        nos, secoes = {n.id: n for n in s.nos}, {x.id: x for x in s.secoes}
        barras = [b for b in s.barras if b.tipo == "grelha_laje" and b.origem[0].motivo.startswith("malha_") and b.origem[0].motivo != ep.MOTIVO
                  and abs(nos[b.no_i].z - 5.10) < 1e-3 and b.largura_tributaria == pytest.approx(0.35)]
        assert {int(nos[b.no_i].x // 10) for b in barras} == {0, 1, 2, 3}
        for b in barras:
            m = dict(b.modificadores)["ELU_vertical"]
            assert secoes[b.secao_id].area * m[0] == pytest.approx(area if nos[b.no_i].x < 29.0 else 0.0525, rel=1e-3)
            assert secoes[b.secao_id].iz * m[2] == pytest.approx(5.359e-4, rel=1e-3)
