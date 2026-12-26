"""CT.3 (D-2541): calha transversal do bloco de EPS bidirecional da treliçada na distribuição, na grelha, nas cargas, na
armadura e na ponte. Edifício da sonda no TQS V26.8.42 (EST-OP-TRE-BIDIR4: Piso 1 do `tools/obra_padrao_lajes_tqs --uni`),
bloco de 12 cm, 36 embaixo e 40 em cima, comprimento 49 e calha 4,5, vigota 13 × 3, capa 4.

À mão (cm): passo ao longo da vigota 49 + 2 · 4,5 = 58; transversal T com alma 9, mesa 58 × 4 e altura 16 − 3 = 13:
A = 58·4 + 9·9 = 313; zc (do topo) = (232·2 + 81·8,5)/313 = 3,68211; I = 58·4³/12 + 232·(zc − 2)² + 9·9³/12 +
81·(8,5 − zc)² = 3392,70 cm⁴ (.GRE do TQS: 3390). Vigota: 49·4 + 9·12 = 304 cm² e 6013,75 cm⁴ (.GRE: 6012).
Célula 58 × 49: a carga q em 58 + 49 cm de nervura: q · 0,58 · 0,49/1,07 = 0,265607 · q. O TQS lista 0,027 tf/m para
G = 0,1 tf/m² e 0,040 para Q = 0,15, nas duas direções. Peso próprio: concreto 0,16·0,58·0,49 − 0,12·0,49·0,40 =
0,021952 m³ e EPS 0,02352 m³: (25 · 0,021952 + 0,018 · 9,80665 · 0,02352)/1,07 = 0,516782 kN/m = 0,0527 tf/m (o TQS, com
2,5 tf/m³: 0,0517; lista 0,051 a 0,052).
"""
import copy
import dataclasses
import math

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha
from estructo.modelo import Criterio
from estructo.modelo import comandos as cm
from estructo.modelo import enchimentos as en
from estructo.modelo.formas_nervura import secao_transversal_da_calha, validar_forma
from estructo.tqs.catalogo_lajes import Enchimento
from tools import obra_padrao_lajes_tqs as lajes

TF = 9.80665
BLOCO = Enchimento("EPS Bidirecional", "H12/40/49", 0.12, 0.36, 0.40, 0.49, 0.045, 0.018 * TF)


def _item(**k):
    return en.item_de_enchimento_tqs(dataclasses.replace(BLOCO, **k), 0.13)


def _edificio(item, angulo=0.0):
    proj = lajes.projeto_lajes(uni=True)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    cm.Historico(proj).executar(en.distribuir_nas_lajes(ed, [x.id for x in pav.lajes], item, 0.04, angulo,
                                                        en.CriteriosDistribuicao()))
    return proj, ed, pav, next(x for x in pav.lajes if x.nome == "L2")


@pytest.fixture(scope="module")
def caso():
    return _edificio(_item())


@pytest.fixture(scope="module")
def grelha_l2(caso):
    proj, ed, pav, l2 = caso
    snap = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, pav.id, 1), pav.id)
    secoes = {s.id: s for s in snap.secoes}
    barras = {}
    for b in snap.barras:
        if b.tipo == "grelha_laje" and b.origem[0].elemento_id == l2.id:
            ni, nj = snap.no(b.no_i), snap.no(b.no_j)
            barras[b.id] = (b, secoes[b.secao_id], "x" if abs(ni.y - nj.y) < 1e-6 else "y")
    return snap, barras


def test_secao_da_transversal():
    f = _item().forma
    t = secao_transversal_da_calha(f, 0.04, 0.03)
    zc = (232 * 2 + 81 * 8.5) / 313
    inercia = 58 * 4 ** 3 / 12 + 232 * (zc - 2) ** 2 + 9 * 9 ** 3 / 12 + 81 * (8.5 - zc) ** 2
    assert inercia == pytest.approx(3392.70, abs=0.01)
    assert (t.area * 1e4, t.inercia * 1e8, t.altura_total) == pytest.approx((313.0, inercia, 0.13))
    assert secao_transversal_da_calha(f, 0.04, 0.12) is None             # aba da altura do bloco: sem nervura
    assert secao_transversal_da_calha(_item(calha=0.0).forma, 0.04, 0.03) is None
    assert validar_forma(dataclasses.replace(f, calha=-0.01)) and validar_forma(dataclasses.replace(f, comprimento=0.0))


def test_calha_no_comprimento_e_passo():
    assert en.passo(_item().forma) == pytest.approx((0.58, 0.49))
    outro = en.item_de_enchimento_tqs(BLOCO, 0.13, True).forma           # 49 = 40 + 2 · 4,5
    assert outro.comprimento == pytest.approx(0.40) and en.passo(outro) == pytest.approx((0.49, 0.49))


def test_distribuicao_a_cada_58(caso):
    *_r, l2 = caso
    xs = sorted({round(v.centro[0], 4) for v in l2.nervura.vazios})
    assert len(xs) > 5 and all(b - a == pytest.approx(0.58) for a, b in zip(xs, xs[1:]))
    # o critério da nervura a cada N blocos não se soma à calha
    com = en.distribuir(l2.contorno, l2.nervura.forma, 0.0, en.CriteriosDistribuicao(blocos_transversal=2))
    sem = en.distribuir(l2.contorno, l2.nervura.forma, 0.0, en.CriteriosDistribuicao())
    assert [v.centro for v in com] == [v.centro for v in sem]


def test_grelha_com_as_duas_secoes_do_tqs(grelha_l2):
    snap, barras = grelha_l2
    assert not snap.erros
    t = [(b, s) for b, s, d in barras.values() if d == "y" and s.forma == "T_nervura"]
    assert len(t) > 50
    for b, s in t:
        assert (s.area * 1e4, s.iy * 1e8) == pytest.approx((313.0, 3392.70), rel=1e-5)
        assert dict(b.modificadores)["grelha"][3] == pytest.approx(1 / 100)
    vigotas = {(round(s.area * 1e4, 2), round(s.iy * 1e8, 2)) for _b, s, d in barras.values()
               if d == "x" and s.forma == "T_nervura"}
    assert (304.0, 6013.75) in vigotas


def test_cargas_iguais_nas_duas_direcoes(grelha_l2):
    snap, barras = grelha_l2
    q = {"PP": 0.516782, "Permanente": 0.1 * TF * 0.265607, "Variável": 0.15 * TF * 0.265607}
    vistas = set()
    for c in snap.cargas:
        if c.barra_id in barras and c.caso in q:
            _b, s, d = barras[c.barra_id]
            if s.forma == "T_nervura" and s.area * 1e4 == pytest.approx(304.0 if d == "x" else 313.0):
                vistas.add((c.caso, d))
                # G e Q: o fator único da laje fecha a área total (D-2324), dentro de 3 %
                assert -c.q[2] == pytest.approx(q[c.caso], rel=1e-5 if c.caso == "PP" else 0.03)
    assert len(vistas) == 6


def test_armadura_da_transversal(caso):
    from estructo.lajes import processamento as pl
    proj, ed, pav, l2 = caso
    lp = pl.processar_pavimento(proj, ed, pav.id, lajes=[l2.id]).lajes[l2.id]
    a = lp.nervura_do_bloco
    assert lp.erro is None and (a.b, a.h, a.direcao) == (pytest.approx(0.09), pytest.approx(0.13), "y")
    # flexão à mão (17.2.2), retângulo 9 × 13 com d' = cobrimento + 0,5 cm; a mínima não governa
    d = 0.13 - pl_cobrimento(proj, ed, pav, l2) - 0.005
    fcd, fyd = ed.fck_do_pavimento(pav) / 1.4 * 1000, 500 / 1.15 * 0.1
    x = d / 0.8 * (1 - (1 - 2 * a.md_pos / (0.85 * fcd * 0.09 * d * d)) ** 0.5)
    assert a.md_pos > 1.0 and a.as_inf == pytest.approx(a.md_pos / ((d - 0.4 * x) * fyd), rel=0.01)
    assert not any("acrescentar na prancha" in t for t in lp.avisos)      # CT.4: as barras saem nas plantas


def pl_cobrimento(proj, ed, pav, laje):
    from estructo.lajes import processamento as pl
    return pl.processar_pavimento(proj, ed, pav.id, lajes=[laje.id]).lajes[laje.id].dimensionamento.parametros.cobrimento


def test_bloco_sem_calha_segue_como_antes():
    proj, ed, pav, l2 = _edificio(_item(calha=0.0, comprimento=1.20))
    snap = grelha.gerar(proj, ed, pav.id, 1)
    assert not [s for s in snap.secoes if s.forma == "T_nervura" and dict(s.dimensoes)["h"] < 0.159]


def _pp(proj, ed, pav, l2):
    """Total do PP nas barras da laje (kN) e a direção das T de cada barra."""
    snap = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, pav.id, 1), pav.id)
    comp = {}
    for b in snap.barras:
        if b.tipo == "grelha_laje" and b.origem[0].elemento_id == l2.id:
            ni, nj = snap.no(b.no_i), snap.no(b.no_j)
            comp[b.id] = math.dist((ni.x, ni.y), (nj.x, nj.y))
    return sum(-c.q[2] * comp[c.barra_id] for c in snap.cargas if c.caso == "PP" and c.barra_id in comp)


def test_sem_as_transversais_na_grelha_o_peso_nao_some(caso):
    """Geometria: laje entre faces 4,85 × 4,85 (vigas de 15), menos os vazios de 0,49 × 0,40 × 0,12, mais o EPS."""
    proj, ed, pav, l2 = copy.deepcopy(caso)
    v = len(l2.nervura.vazios) * 0.49 * 0.40 * 0.12
    geometria = 25 * (4.85 ** 2 * 0.16 - v) + 0.018 * TF * v
    assert _pp(proj, ed, pav, l2) == pytest.approx(geometria, rel=0.05)
    proj.criterios.append(Criterio("grelha_trelicada_travamentos", 0, "edifício", ed.id))
    assert _pp(proj, ed, pav, l2) == pytest.approx(geometria, rel=0.05)


def test_folga_entre_blocos_nao_soma_a_calha():
    """As abas encostam: com folga de 1 cm o passo segue 58, e a transversal segue a T dimensionada."""
    assert en.passo(_item().forma, 0.01) == pytest.approx((0.58, 0.49))
    assert en.passo(_item(calha=0.0).forma, 0.01) == pytest.approx((0.50, 0.49))


def test_altura_da_vigota_por_laje(caso):
    from estructo.lajes import processamento as pl
    proj, ed, pav, l2 = copy.deepcopy(caso)
    proj.criterios.append(Criterio("lajes_enchimento_altura_vigota", 0.05, "elemento", l2.id))
    lp = pl.processar_pavimento(proj, ed, pav.id).lajes
    assert lp[l2.id].nervura_do_bloco.h == pytest.approx(0.11)
    assert {round(x.nervura_do_bloco.h, 6) for k, x in lp.items() if k != l2.id} == {0.13}


def test_vigotas_a_90_graus():
    proj, ed, pav, l2 = _edificio(_item(), 90.0)
    from estructo.lajes import processamento as pl
    a = pl.processar_pavimento(proj, ed, pav.id, lajes=[l2.id]).lajes[l2.id].nervura_do_bloco
    assert a.direcao == "x" and a.h == pytest.approx(0.13) and a.md_pos > 1.0
    # comprimento da barra: 4,85 entre faces + 2 · (base 13 − cobrimento) para cima em 5 cm
    assert 485 < a.c_barra_cm <= 515


def test_ida_e_volta_do_tqs(caso):
    from estructo.tqs import ida
    _proj, ed, pav, l2 = caso
    avisos = []
    d = ida._trelicada(ed, pav, l2, avisos)
    assert not avisos and d["catalogo_tqs"] == ["EPS Bidirecional", "H12/40/49"]
    assert d["x"] == pytest.approx([9.0, 40.0, 0.0]) and d["y"] == pytest.approx([9.0, 49.0, 0.0])
    assert d["linha_trelicada"] == pytest.approx([1, 9.0, 3.0, 13.0, 3.0, 0]) and len(d["vazios"]) == len(l2.nervura.vazios)
    assert {(v["dx"], v["dy"]) for v in d["vazios"]} == {(49.0, 40.0)}


def test_importa_o_nerv_com_as_duas_direcoes():
    from tests import test_tqs_trelicada_t10l as t10
    topo = (t10.TOPO.replace("LNY 0.00 DNY 0.00", "LNY 9.00 DNY 49.00").replace("H12/40/100", "H12/40/49")
            .replace("EPS Unidirecional", "EPS Bidirecional").replace("ESX100.0000", "ESX 49.0000"))
    laje, _s, _pp = t10._somatorio(topo)
    f = laje.nervura.forma
    assert f.tipo == "unidirecional" and (f.calha, f.comprimento, f.intereixo_x) == pytest.approx((0.045, 0.49, 0.49))
    assert laje.nervura.angulo == 0.0 and [round(v.medida_x, 3) for v in laje.nervura.vazios] == [0.0, 0.0, 0.6]


def test_quadro_desenha_a_calha():
    from estructo_ui.janelas.esquema_enchimento import QuadroEnchimento, cotas_do_bloco, faces_do_bloco
    q = en.esquema_do_item(_item(), 0.03)
    assert (q.x_inferior, q.x_superior, q.calha, q.altura_aba) == pytest.approx((0.58, 0.49, 0.045, 0.03))
    cotas = cotas_do_bloco(q)
    assert [c[0] for c in cotas] == pytest.approx([0.58, 0.36, 0.12, 0.49, 0.40, 0.045])
    for valor, a, b, _s in cotas:
        assert sum((i - j) ** 2 for i, j in zip(a, b)) ** 0.5 == pytest.approx(valor)
    abas = [f for t, f in faces_do_bloco(q) if t == "topo" and all(z == pytest.approx(0.03) for *_xy, z in f)]
    assert len(abas) == 2
    assert "nervura transversal de 9 cm a cada 58 cm" in QuadroEnchimento._texto(q, True)
    assert en.esquema_do_item(_item(calha=0.0), 0.03).x_inferior == pytest.approx(0.49)
