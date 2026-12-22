"""VI.10d5f (OBRA-4 × TQS): laje rebaixada no corte da RPU (piscina) não puxa o cabo para baixo.

Achado na OBRA-4 (relatório 4.8): a RPU que nasce na borda da piscina (laje rebaixada 1,53 m) tinha a 1ª estação do
corte só na laje da piscina; a referência do cabo ia ao fundo dela e o perfil descia 1,5 m nos primeiros 50 cm. No
TQS a seção dessas estações é a da laje da RPU (h = 12, ycg = 6 na OBRA-4). Regra (D-1519): a seção da RPU é a da laje
protendida dela, a laje com mais área no corte ao longo da RPU; laje do corte cujo concreto não cruza a altura dessa
(rebaixo ou degrau maior que a espessura) fica fora da seção; estação só com ela toma a seção vizinha (regra das
estações sem laje). Oráculos à mão em cada teste.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo.lajes import elevacao_rpu as el
from estructo.modelo import protensao_lajes as pl


def _laje(x0, x1, y0, y1, rebaixo, h, nome):
    return NS(nome=nome, contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], rebaixo=rebaixo, espessura=h,
              nervura=None)


def _rpu(largura=2.0, x1=10.0):
    return pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (x1, 0.0)], largura=largura)


def _env(xs):
    return NS(pontos=[(x, 0.0) for x in xs], tangentes=[(1.0, 0.0)] * len(xs), s=list(xs))


XS = [0.1 * i for i in range(101)]


def test_rpu_que_nasce_na_piscina_segue_a_laje_dela():
    """Laje da RPU L1 (x 0,45..10, topo 0, h 0,20) e piscina L2 (x −3..0,45, rebaixo 1,53, h 0,15).
    Estações x = 0..0,4 só cortam a piscina: concreto de −1,68 a −1,53, fora de −0,20..0 → saem e tomam a seção
    vizinha (L1): 2,0 × 0,20 com topo 0. Todas as seções iguais; referência do cabo = −0,20 (antes: −1,68)."""
    pav = NS(lajes=[_laje(0.45, 10.0, -5, 5, 0.0, 0.20, "L1"), _laje(-3.0, 0.45, -5, 5, 1.53, 0.15, "L2")], rtes=[])
    avisos: list[str] = []
    secs = el.secoes_da_rpu(pav, _rpu(), _env(XS), avisos)
    assert all([tuple(round(v, 6) for v in r) for r in sc.retangulos] == [(2.0, 0.0, 0.2)] for sc in secs)
    assert min(sc.fundo for sc in secs) == pytest.approx(-0.20)
    assert any("L2" in a for a in avisos)


def test_faixa_parcial_em_laje_rebaixada_fica_fora_da_secao():
    """Corte de 2,0 m (y −1..1): L1 (y −1..0,5, topo 0, h 0,20) e L3 (y 0,5..1, rebaixo 0,40, h 0,10: concreto
    −0,50..−0,40, abaixo do fundo −0,20 de L1). Seção = só L1, 1,5 × 0,20: A = 0,30 m², cg = −0,10, fundo e topo do
    cabo −0,20 e 0 (antes, com L3, a «altura» ia a 0,50 e o topo do cabo a −0,40)."""
    pav = NS(lajes=[_laje(0, 10, -1.0, 0.5, 0.0, 0.20, "L1"), _laje(0, 10, 0.5, 1.0, 0.40, 0.10, "L3")], rtes=[])
    secs = el.secoes_da_rpu(pav, _rpu(), _env(XS))
    sc = secs[50]
    assert [tuple(round(v, 6) for v in r) for r in sc.retangulos] == [(1.5, 0.0, 0.2)]
    assert sc.area == pytest.approx(0.30) and sc.cg == pytest.approx(-0.10)
    assert sc.fundo_cabo == pytest.approx(-0.20) and sc.topo_cabo == pytest.approx(0.0)


def test_rebaixo_menor_que_a_espessura_continua_na_secao():
    """L4 rebaixada 0,08 com h 0,12 (concreto −0,20..−0,08) cruza a altura de L1 (−0,20..0): fica, como hoje
    (D-1153: o cabo passa pela parte mais fina, topo −0,08)."""
    pav = NS(lajes=[_laje(0, 10, -1.0, 0.5, 0.0, 0.20, "L1"), _laje(0, 10, 0.5, 1.0, 0.08, 0.12, "L4")], rtes=[])
    sc = el.secoes_da_rpu(pav, _rpu(), _env(XS))[50]
    assert sorted(tuple(round(v, 6) for v in r) for r in sc.retangulos) == [(0.5, -0.08, 0.12), (1.5, 0.0, 0.2)]
    assert sc.topo_cabo == pytest.approx(-0.08)


def test_cabo_da_rpu_da_piscina_nao_desce():
    """Elevação inteira com momentos de vão simples: cabo entre os limites da laje de 0,20 (cobrimentos 3,5 cm,
    bainha 12,7 mm: raio 0,635 + 0,15 = 0,785 cm → z de 4,285 a 15,715 cm acima do fundo −0,20)."""
    pav = NS(lajes=[_laje(0.45, 10.0, -5, 5, 0.0, 0.20, "L1"), _laje(-3.0, 0.45, -5, 5, 1.53, 0.15, "L2")], rtes=[])
    rpu = _rpu()
    secs = el.secoes_da_rpu(pav, rpu, _env(XS))
    m = [10.0 * x * (10.0 - x) for x in XS]
    ev = el.elevacao(rpu, secs, XS, m, [0.0] * len(XS))
    zs = [ev.cabo.z(x * 100.0) for x in XS]
    lo, hi = el.limites_do_cabo(rpu, secs[50])
    assert ev.referencia == pytest.approx(-0.20)
    assert min(zs) >= lo - 1e-6 and max(zs) <= 20.0


def test_ponta_do_cabo_na_borda_da_piscina_fica_na_laje_da_rpu():
    """Ponta do cabo em x = 0,45 (borda comum de L2, a piscina, listada antes, e L1): a espessura sob o cabo é a de
    L1 (20 cm), não a da piscina (15 cm); dentro da piscina (x = 0,2) não há laje da RPU (None: a elevação usa a
    vizinha)."""
    from estructo.lajes import elevacao_cabos as ecab
    pav = NS(lajes=[_laje(-3.0, 0.45, -5, 5, 1.53, 0.15, "L2"), _laje(0.45, 10.0, -5, 5, 0.0, 0.20, "L1")], rtes=[])
    rpu = _rpu()
    assert el.laje_da_rpu(pav, rpu).nome == "L1"
    assert ecab._espessura_no_ponto(pav, rpu, (0.45, 0.0), 0.0) == pytest.approx(20.0)
    assert ecab._espessura_no_ponto(pav, rpu, (0.2, 0.0), 0.0) is None
    # cabo avulso (sem RPU): como antes, a 1ª laje que contém o ponto
    assert ecab._espessura_no_ponto(pav, None, (0.45, 0.0), 0.0) == pytest.approx(15.0)


def test_3d_topo_da_ponta_na_borda_da_piscina():
    """`cabos_3d._Topos`: o ponto na borda comum acha a piscina primeiro (topo −1,53); só com as lajes na altura da
    RPU e a preferida, o topo é o de L1 (0)."""
    from estructo.lajes import cabos_3d as c3
    prismas = [NS(tipo="Laje", contorno=[(-3, -5), (0.45, -5), (0.45, 5), (-3, 5)], z1=-1.53, elemento_id="L2"),
               NS(tipo="Laje", contorno=[(0.45, -5), (10, -5), (10, 5), (0.45, 5)], z1=0.0, elemento_id="L1")]
    t = c3._Topos(prismas)
    assert t.topo((0.45, 0.0)) == (-1.53, "L2")
    assert t.topo((0.45, 0.0), {"L1"}, "L1") == (0.0, "L1")
    assert t.topo((0.2, 0.0), {"L1"}, "L1") is None
