"""CT.7 (D-2545): junto do shaft da treliçada, a vigota com o esforço da barra dela na grelha e os negativos cortados."""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as pl
from estructo.lajes import trelicada as tl
from estructo.modelo import comandos
from estructo.modelo import elementos as el
from estructo.modelo import enchimentos as en
from tests.test_calha_trelicada_ct3 import _edificio, _item

C = 0.025                                   # cobrimento da laje de teste


def _processar(x0, x1, y0=2.0, y1=3.0, angulo=0.0):
    """A L1 (5 × 5 m, vigotas em x, ou em y com 90°) com um shaft de x0 a x1, y de 2 a 3 m."""
    proj, ed, pav, _l2 = _edificio(_item(), angulo)
    l1 = next(x for x in pav.lajes if x.nome == "L1")
    pav.aberturas.append(el.Abertura("A1", laje_id=l1.id, contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))
    comandos.Historico(proj).executar(
        en.distribuir_nas_lajes(ed, [l1.id], _item(), 0.04, angulo, en.CriteriosDistribuicao()))
    res = pl.processar_pavimento(proj, ed, pav.id)
    return res, res.lajes[l1.id]


@pytest.fixture(scope="module")
def no_meio():
    return _processar(2.0, 3.0)


def _maximos(res, lp, y, d=0.0, eixo=0, metade=(0.0, 5.0)):
    """(maior M+, maior |V| a partir de `d` das faces das vigas) das barras da vigota em y (`eixo` 1: em x), somados aqui
    da grelha; o V só no trecho `metade` do vão."""
    snap = res.grelha.snapshot
    elu = [c for c in res.grelha.combinacoes if c.finalidade == cb.ELU]
    m = v = 0.0
    for b in snap.barras:
        i, j = snap.no(b.no_i), snap.no(b.no_j)
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != lp.laje_id or max(
                abs((i.y, i.x)[eixo] - y), abs((j.y, j.x)[eixo] - y)) > 1e-3:
            continue
        for e in cm.estacoes(snap, b.id):
            for c in elu:
                ef = [[f * float(w) for w in cm.esforcos_na_estacao(snap, res.grelha.resultados[k], e)]
                      for k, f in c.parcelas]
                m = max(m, -sum(q[4] for q in ef))
                u = cm.ponto_da_estacao(snap, e)[eixo]
                if 0.075 + d - 1e-6 <= u <= 4.925 - d + 1e-6 and metade[0] - 1e-6 <= u <= metade[1] + 1e-6:
                    v = max(v, abs(sum(q[2] for q in ef)))
    return m, v


def test_vigota_ao_lado_do_shaft_com_o_esforco_da_barra_dela(no_meio):
    """A largura tributária da barra cai de 0,49 para 0,26 m ao lado do shaft: M/0,26 · 0,49 dava Md 17,0 e V 16,3 kN onde
    a barra tinha 8,9 kN·m e 10,0 kN (com a tira maciça na grelha, CT.9, 6,0 e 8,5)."""
    res, lp = no_meio
    vig = next(v for v in lp.trelicada.vigotas if abs(v.coord - 1.99) < 0.01)
    m, v = _maximos(res, lp, vig.linha_grelha)
    assert vig.md == pytest.approx(m, rel=1e-3)
    assert vig.v_face == pytest.approx(v, rel=1e-3)
    assert vig.v <= v * 1.001 and vig.cortante_ok
    assert not any("vigota em 1.99 m: cortante" in a for a in lp.avisos)


def test_nenhuma_vigota_com_menos_cortante_que_a_barra(no_meio):
    """E do outro lado do shaft, onde a tributária cresce (0,71 m), a vigota não sai com menos que a barra; V a d da
    face (19.4.1), d = 16 − 2,5 − 0,25 cm ou mais."""
    res, lp = no_meio
    for vig in lp.trelicada.vigotas:
        assert vig.v == pytest.approx(_maximos(res, lp, vig.linha_grelha, 0.13)[1], rel=1e-3), vig.coord


def test_linhas_do_macico_tem_armadura(no_meio):
    """O esforço que saiu das vigotas não fica sem armadura: cada linha do maciço ao lado é de uma tira armada (CT.9), com pelo
    menos o momento dela."""
    res, lp = no_meio
    ys = {round(f.coord, 3) for f in lp.momentos.faixas["x"]} - {round(v.linha_grelha, 3) for v in lp.trelicada.vigotas}
    ys = {y for y in ys if 1.5 < y < 3.5}
    assert ys
    for y in ys:
        tiras = [t for t in lp.tiras_do_shaft if t.tira[0] < y < t.tira[1]]
        assert tiras and max(t.armadura.md_pos for t in tiras) >= _maximos(res, lp, y)[0] - 1e-6


def test_divisor_da_linha_e_a_largura_da_vigota():
    """A mão: a linha com 1 m a 0,49 e 3 m a 0,70 (shaft comprido) → 0,49 em todas; a justaposta fica com 0,09; a da borda,
    com 0,62 m por causa do maciço junto da viga, também leva a barra inteira; duas vigotas na mesma linha: a tributária."""
    from types import SimpleNamespace as N
    nos = [N(id=k, x=x, y=y) for k, (x, y) in enumerate([(0, 1), (1, 1), (4, 1), (0, 2), (4, 2), (0, 3), (4, 3)])]
    origem = [N(elemento_id="L", motivo="malha_x")]

    def barra(i, a, b, w):
        return N(id=i, tipo="grelha_laje", origem=origem, no_i=a, no_j=b, largura_tributaria=w)
    snap = N(nos=nos, no=lambda i: nos[i], barras=[barra("a", 0, 1, 0.49), barra("b", 1, 2, 0.70), barra("c", 3, 4, 0.09),
                                                   barra("d", 5, 6, 0.62)])
    assert tl.larguras_das_linhas(snap, "L", "x", {1.0: 0.49, 2.0: 0.09, 3.0: 0.49}) == {
        "a": 0.49, "b": 0.49, "c": 0.09, "d": 0.49}
    assert tl.larguras_das_linhas(snap, "L", "x", {0.95: 0.3, 1.05: 0.3, 2.0: 0.09}) == {"c": 0.09}


@pytest.mark.parametrize("shaft, angulo", [((1.0, 2.0, 3.6, 3.0), 0.0), ((1.5, 1.0, 2.9, 4.0), 90.0)])
def test_shaft_comprido_nao_deixa_a_vigota_com_menos_que_a_barra(shaft, angulo):
    """Com o shaft comprido a tributária de 0,70 m vale na maior parte da linha: a vigota ao lado não sai com V/0,70 · 0,49. O V da
    vigota é o do apoio que governa (V/VRd1, D-1452), então vale o máximo de uma das metades do vão, e o aviso sai se passa."""
    res, lp = _processar(shaft[0], shaft[2], shaft[1], shaft[3], angulo)
    assert len({v.linha_grelha for v in lp.trelicada.vigotas}) >= 9
    for vig in lp.trelicada.vigotas:
        metades = [_maximos(res, lp, vig.linha_grelha, 0.13, int(angulo == 90.0), t)[1] for t in ((0.0, 2.5), (2.5, 5.0))]
        assert min(abs(vig.v - v) for v in metades) <= 2e-3 * vig.v, (vig.coord, vig.v, metades)
        assert vig.v >= min(metades) * 0.998


def test_negativo_na_face_com_o_momento_da_barra():
    """Shaft encostado na viga: a nervura leva na face o Md da barra dela, junto com o da tira maciça encostada (CT.9)."""
    _res, lp = _processar(4.0, 4.85)
    snap = _res.grelha.snapshot
    elu = [c for c in _res.grelha.combinacoes if c.finalidade == cb.ELU]
    face = [f for f in lp.momentos.faixas_face["x1"] if abs(f.coord - 1.99) < 0.01]
    assert face
    (f,) = face
    maior = 0.0
    for b in snap.barras:
        i, j = snap.no(b.no_i), snap.no(b.no_j)
        if b.tipo == "grelha_laje" and b.origem[0].elemento_id == lp.laje_id and max(abs(i.y - f.coord), abs(j.y - f.coord)) < 1e-3:
            for e in cm.estacoes(snap, b.id):
                if cm.ponto_da_estacao(snap, e)[0] <= 4.925 + 1e-6 and cm.ponto_da_estacao(snap, e)[0] >= 4.0:
                    maior = max([maior] + [sum(k * float(cm.esforcos_na_estacao(snap, _res.grelha.resultados[c0], e)[4])
                                               for c0, k in c.parcelas) for c in elu])
    assert f.m_barra_max == pytest.approx(maior, rel=1e-3)
    juntas = tl._juntar_na_tira(lp.momentos.faixas_face["x1"], lp.momentos.tiras)
    dela = min(juntas, key=lambda q: abs(q.coord - 1.93))
    assert dela.m * dela.largura > maior and all(abs(q.coord - 1.99) > 0.01 for q in juntas)


def _negativos(lp, papel):
    return [(p, f) for p in lp.armacao.posicoes if p.papel == papel for f in p.faixas]


def _barras(f):
    n = f.quantidade
    return [f.inicio[1] + k * (f.fim[1] - f.inicio[1]) / max(n - 1, 1) for k in range(n)]


@pytest.mark.parametrize("x0, x1", [(0.6, 1.6), (3.8, 4.85), (4.0, 4.5)])
def test_nenhum_negativo_atravessa_o_shaft_e_o_aco_e_reposto(x0, x1):
    res, lp = _processar(x0, x1)
    for papel in (dm.NEGATIVA_BORDA, dm.NEGATIVA_CONTINUIDADE):
        for p, f in _negativos(lp, papel):
            a, b = f.eixo[0][0], f.eixo[1][0]
            assert round((b - a) * 100) == p.trechos[1]
            dentro = [y for y in _barras(f) if 2.0 - C < y < 3.0 + C]
            if dentro:
                assert b <= x0 - C + 1e-6 or a >= x1 + C - 1e-6 or not (a < x1 and b > x0)
            assert a < 0.0 or a < 5.0 < b            # toda barra passa por um apoio
    # reposição: a faixa de 1 m do shaft perde 1/passo barras; metade do aço de cada lado, somada à tela
    papel = dm.NEGATIVA_BORDA if x0 < 1.0 else dm.NEGATIVA_CONTINUIDADE
    inteira = 105 if x0 < 1.0 else 300
    (bitola, passo), = {(p.bitola, p.espacamento) for p, _f in _negativos(lp, papel)}
    sobram = sum(f.quantidade for p, f in _negativos(lp, papel) if p.trechos[1] == inteira)
    assert 0 < sobram <= 3.85 / passo + 2            # duas faixas nos 3,85 m que sobram do vão livre de 4,85 m
    assert len(lp.reforcos_aberturas) == 2
    for r in lp.reforcos_aberturas:
        area = r.n * math.pi * r.phi ** 2 / 400
        assert r.direcao == "x" and area >= r.as_nec
        assert r.as_nec >= 1.0 / passo * math.pi * (bitola / 10) ** 2 / 4 / 2
        if papel == dm.NEGATIVA_CONTINUIDADE:         # sobre a viga comum, até onde iam as barras cortadas
            assert r.eixo[1][0] == pytest.approx(6.505, abs=1e-3)


@pytest.mark.parametrize("x1", [4.85, 4.98, 5.0])       # até a face, a menos de um cobrimento do eixo e no eixo da viga
def test_shaft_encostado_na_viga_deixa_a_barra_da_vizinha_como_a_de_borda(x1):
    _res, lp = _processar(3.8, x1)
    (p, f), = [(p, f) for p, f in _negativos(lp, dm.NEGATIVA_CONTINUIDADE) if p.trechos[1] < 300]
    viga = lp.painel.apoios["x1"]
    assert f.eixo[0][0] == pytest.approx(5.0 - viga.b / 2 + viga.cobrimento) and f.eixo[1][0] == pytest.approx(6.505)
    assert p.trechos == [15, 155, 0]
    ys = _barras(f)                                   # cobrem a faixa de 1 m do shaft com o passo do negativo
    assert max(b - a for a, b in zip(ys, ys[1:])) <= p.espacamento + 1e-6
    assert ys[0] - 2.0 <= p.espacamento and 3.0 - ys[-1] <= p.espacamento


def test_shaft_longe_dos_apoios_nao_muda_os_negativos(no_meio):
    _res, lp = no_meio
    assert [(p.papel, p.trechos, f.quantidade) for p in lp.armacao.posicoes for f in p.faixas] == [
        (dm.NEGATIVA_BORDA, [15, 105, 0], 25), (dm.NEGATIVA_CONTINUIDADE, [0, 300, 0], 25)]
    assert all(r.c_cm == 200 for r in lp.reforcos_aberturas)
