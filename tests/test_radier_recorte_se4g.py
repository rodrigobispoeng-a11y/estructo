"""SE.4g (D-2852): o radier de contorno recortado. O reforço de momento no canto reentrante passa pelo vértice, dentro do concreto, e a malha tem barra
junto da borda do recorte. Contas à mão no próprio teste; no modelo inteiro, cada barra é conferida contra o polígono do radier."""
from __future__ import annotations

import math

import pytest
from shapely.geometry import LineString, Polygon

from estructo.fundacoes import radier as ra
from estructo.fundacoes import radier_armacao as rar
from estructo.fundacoes import radier_furos as rf
from estructo.fundacoes import radier_recorte as rc

L = [(0.0, 0.0), (12.0, 0.0), (12.0, 4.0), (7.0, 4.0), (7.0, 7.0), (0.0, 7.0)]              # canto reentrante em (7; 4)
COB = 0.03


def _linha(t, s0, s1, m=300.0, largura=0.35):
    return ra.Trecho("y", t, s0, s1, largura, {ra.SUPERIOR: m, ra.INFERIOR: 0.0}, {ra.SUPERIOR: 0.6 * m})


def test_faixa_do_vertice_fica_no_concreto_com_a_mesma_forca():
    """Linhas em x = 6,475 e 6,825 e uma em cima da borda x = 7,00: a faixa ia de 6,30 a 7,175 (0,875 m). Acaba em 7,00 − 0,03 = 6,97 (0,67 m), e o momento
    por metro sobe 0,875 ÷ 0,67 = 1,306."""
    zona = [_linha(6.475, 3.85, 4.55), _linha(6.825, 3.85, 4.55), _linha(7.0, 3.85, 4.2)]
    (parte,) = rc.repartir(zona, L, "y", COB)
    assert min(z.t - z.largura / 2 for z in parte) == pytest.approx(6.30) and max(z.t + z.largura / 2 for z in parte) == pytest.approx(6.97)
    assert all(z.m[ra.SUPERIOR] == pytest.approx(300.0 * 0.875 / 0.67) and z.m_freq[ra.SUPERIOR] == pytest.approx(180.0 * 0.875 / 0.67) for z in parte)
    assert (min(z.s0 for z in parte), max(z.s1 for z in parte)) == (3.85, 4.55)


def test_faixa_que_segue_pelo_braco_vira_duas():
    """Antes do vértice (x < 7) os trechos passam de y = 4; depois dele acabam na borda y = 4: duas faixas, e a segunda não perde nada."""
    antes, depois = [_linha(6.4, 3.0, 4.6), _linha(6.75, 3.0, 4.6)], [_linha(7.35, 3.0, 4.0), _linha(7.7, 3.0, 4.0)]
    a, b = rc.repartir(antes + depois, L, "y", COB)
    assert {round(z.t, 2) for z in a} == {6.4, 6.75} and max(z.s1 for z in a) == 4.6
    assert {z.t for z in b} == {7.35, 7.7} and all(z.m[ra.SUPERIOR] == pytest.approx(300.0) for z in b)


def test_sem_recorte_no_caminho_a_zona_e_a_mesma():
    zona = [_linha(3.0, 3.0, 4.6), _linha(3.35, 3.0, 4.6)]
    assert rc.repartir(zona, L, "y", COB) == [zona]


def test_malha_com_barra_junto_do_recorte():
    """Barras em y: em 0,03, em 6,97 (junto da borda x = 7) e em 11,97, com no máximo 20 cm entre elas: ⌈6,94 ÷ 0,2⌉ + ⌈5,00 ÷ 0,2⌉ + 1 = 35 + 25 + 1."""
    assert rf.beiras(L, [], "y", COB) == [6.97] and rf.beiras(L, [], "x", COB) == [3.97]
    ts = rar.linhas_da_malha([L], "y", 0.20, COB, rf.beiras(L, [], "y", COB))
    assert len(ts) == 61 and 6.97 in ts and (ts[0], ts[-1]) == (0.03, 11.97)
    assert max(b - a for a, b in zip(ts, ts[1:])) <= 0.20 + 1e-9
    retangulo = [(0.0, 0.0), (12.0, 0.0), (12.0, 7.0), (0.0, 7.0)]
    assert rf.beiras(retangulo, [], "y", COB) == []


@pytest.fixture(scope="module")
def radier_em_l():
    from estructo.aplicacoes import pilares_do_modelo as pm
    from tools.bench.capturar_radier import projeto
    proj = projeto(0.60, 1.0, admissivel=250.0, recorte=True)
    ed = proj.edificios[0]
    (r,) = ra.do_edificio(proj, ed, pm.portico_resolvido(proj, ed, "radier"))
    return r


def test_radier_em_l_atende_com_o_canto_armado(radier_em_l):
    r = radier_em_l
    assert not any(z.avisos for z in r.reforcos) and r.wk <= r.wk_lim
    (z,) = [z for z in r.reforcos if z.face == ra.SUPERIOR and z.direcao == "y"]
    malha = r.malha(ra.SUPERIOR, "y")
    # 6,475 − 0,0875 a 7,0875 do cálculo, cortada em 6,97; as barras passam de cada lado do vértice (y = 4) mais que d + ℓb
    alem = malha.d + ra.ancoragem(z.bitola, _par(r), ra.SUPERIOR, r.h)
    assert z.t[1] == pytest.approx(6.97) and z.s[0] <= 4.0 - alem and z.s[1] >= 4.0 + alem and z.ganchos == (False, False)
    # a armadura da faixa equilibra o momento dela: As·fyd·0,9d ≤ MRd, com z ≥ 0,9d nesta taxa
    as_ = (z.as_efetiva + malha.as_efetiva) * 1e-4
    assert as_ * 500e3 / 1.15 * 0.98 * malha.d >= z.md
    assert as_ * 500e3 / 1.15 * 0.90 * malha.d >= max(t.m[ra.SUPERIOR] for t in r.trechos if t.direcao == "y")


def _par(r):
    from types import SimpleNamespace
    return SimpleNamespace(fyk=500.0, fck=r.fck)


def test_todas_as_barras_dentro_do_concreto(radier_em_l):
    """Cada barra da malha e dos reforços, onde está desenhada a faixa dela, a um cobrimento de todas as bordas (menos meio centímetro de arredondamento)."""
    from estructo.lajes.furos import posicoes_na_faixa
    dentro = Polygon(L).buffer(-(COB - 0.005), join_style="mitre")
    total = 0
    for p in radier_em_l.posicoes:
        for f in p.faixas:
            for v in posicoes_na_faixa(f):
                a, b = ([(q[0], v) for q in (f.eixo[0], f.eixo[-1])] if p.direcao == "x" else [(v, q[1]) for q in (f.eixo[0], f.eixo[-1])])
                assert dentro.covers(LineString([a, b])), (p.numero if hasattr(p, "numero") else p.papel, a, b)
                total += 1
    assert total > 4 * 30 and math.isfinite(radier_em_l.peso_aco)
