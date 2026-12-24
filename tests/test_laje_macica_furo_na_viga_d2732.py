"""VI.11e3t2 (24/12/2026, D-2732): furo da laje maciça encostado na face da viga (NBR 6118:2023, 13.2.5.2 e 20.2). Oráculos à mão.

Painel sintético dos testes da D-508: laje 4,0 × 5,0 m entre eixos, vigas de 20 cm (cobrimento 3,0 cm), h = 10 cm, c = 2,5 cm; faces das
vigas em x de 0,10 a 3,90 e em y de 0,10 a 4,90. Furo de 60 × 60 cm encostado na viga y0: de (1,70; 0,10) a (2,30; 0,70).

Positivo em x: ø 10, de y = 0,16 a 4,84 a cada 12 cm, reta de −0,07 a 4,07, [5, 414, 5].
1. Cortadas: y < 0,70 + 0,025 = 0,725: 0,16; 0,28; 0,40; 0,52; 0,64 → 5 barras.
2. As,int = 5 × 0,7854 = 3,927 cm². Do lado da viga não há laje: tudo do outro lado → 3,927/0,7854 = 5 ø 10, a partir de
   0,70 + 0,025 + 0,005 = 0,73, a cada 5 cm até 0,93; comprimento da D-508 (50 cm além de cada face): 1,20 a 2,80.
Positivo em y: ø 10, de x = 0,16 a 3,88 a cada 12 cm (32 barras), reta de −0,07 a 5,07.
3. Cortadas: 1,675 < x < 2,325: 1,72; 1,84; 1,96; 2,08; 2,20; 2,32 → 6. Um toco só, de 0,725 a 5,07 (434,5 → 435 cm); dentro da largura da
   viga não fica pedaço de barra.
4. Reforço em y: 4,712/2 → 3 ø 10 de cada lado, de −0,07 (onde começavam as cortadas) a 0,70 + 0,50 = 1,20: C = 127.
Negativo de continuidade em y sobre a viga y0 (vizinha embaixo): ø 10, reta de −1,00 a 1,00, [5, 200, 5], nas mesmas posições.
5. O pedaço da vizinha vai até a face menos o cobrimento da viga: −1,00 a 0,07 → 107 cm, com a dobra na viga de máx(h − 2c = 5; 15) = 15 cm: [5, 107, 15].
   O pedaço de 0,725 a 1,00 não fica. Reforço de cima de −1,00 a 1,20 (C = 220), 3 ø 10 de cada lado.
"""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import furos as fu
from estructo.lajes import painel as pn

pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo")   # os mesmos padrões dos oráculos da D-508

FURO = (1.70, 0.10, 2.30, 0.70)
C = 0.025


def _painel(furo=FURO, vizinha="v0"):
    apoios = {lado: pn.Apoio(lado, "v", "V", 0.20, 0.03) for lado in pn.LADOS}
    apoios["y0"] = replace(apoios["y0"], vizinha_id=vizinha)
    return pn.Painel("L", "L1", 0.0, 0.0, 4.0, 5.0, 0.10, apoios, 2.0, (furo,))


def _em_x():
    f = am.Faixa([(-0.07, 2.5), (4.07, 2.5)], (2.0, 0.16), (2.0, 4.84), 40, "", "x", "x")
    return am.PosicaoLaje(1, dm.POSITIVA_2D, dm.INFERIOR, "x", 10.0, 0.12, [5, 414, 5], [f])


def _em_y(a=-0.07, b=5.07, trechos=(5, 514, 5), papel=dm.POSITIVA_2D, face=dm.INFERIOR):
    f = am.Faixa([(2.0, a), (2.0, b)], (0.16, 0.5), (3.88, 0.5), 32, "y0" if face == dm.SUPERIOR else "", "y", "y")
    return am.PosicaoLaje(1, papel, face, "y", 10.0, 0.12, list(trechos), [f])


def _continuidade(a=-1.0, b=1.0):
    return _em_y(a, b, (5, am._cm(b - a), 5), dm.NEGATIVA_CONTINUIDADE, dm.SUPERIOR)


def _ts(f):
    return [round(t, 4) for t in fu.posicoes_na_faixa(f)]


@pytest.mark.norma("NBR 6118", "13.2.5.2")
def test_reforco_paralelo_a_viga_todo_do_outro_lado():
    _n, cortadas, _av = fu.interromper([_em_x()], _painel(), FURO, C, _painel())
    assert cortadas[(dm.INFERIOR, "x")] == [(5, 10.0, -0.07, 4.07)]
    (r,), avisos = fu.reforcar(cortadas, _painel(), FURO, C, 30.0)
    assert r.trechos == [0, 160, 0] and _ts(r.faixas[0]) == pytest.approx([0.73, 0.78, 0.83, 0.88, 0.93])
    assert len(avisos) == 1 and "do lado oposto à viga" in avisos[0]


def test_excesso_do_pico_do_lado_da_viga_passa_para_o_outro():
    """1,0 cm² pedido no lado da viga e 0,5 no outro: 3,927 + 1,5 = 5,427 cm² → 6,9 → 7 ø 10."""
    _n, cortadas, _av = fu.interromper([_em_x()], _painel(), FURO, C, _painel())
    extra = {(dm.INFERIOR, "x", -1.0): 1.0, (dm.INFERIOR, "x", 1.0): 0.5}
    (r,), _av = fu.reforcar(cortadas, _painel(), FURO, C, 30.0, extra=extra)
    assert r.quantidade == 7


def test_positivo_perpendicular_sem_pedaco_dentro_da_viga():
    novas, cortadas, avisos = fu.interromper([_em_y()], _painel(), FURO, C, _painel())
    (toco,) = [p for p in novas if p.trechos != [5, 514, 5]]
    assert toco.trechos == [0, 435, 5] and toco.quantidade == 6 and avisos == []
    reforcos, avisos = fu.reforcar(cortadas, _painel(), FURO, C, 30.0)
    assert [(r.trechos, r.quantidade) for r in reforcos] == [([0, 127, 0], 3)] * 2
    assert not [a for a in avisos if "limita" in a]


def test_negativo_da_vizinha_ancora_na_viga_e_nao_continua_depois_do_furo():
    novas, cortadas, _av = fu.interromper([_continuidade()], _painel(), FURO, C, _painel())
    (toco,) = [p for p in novas if p.quantidade == 6]
    assert toco.trechos == [5, 107, 15]
    assert [q[1] for q in toco.faixas[0].eixo] == pytest.approx([-1.0, 0.07])
    reforcos, _av = fu.reforcar(cortadas, _painel(), FURO, C, 30.0)
    assert [(r.trechos, r.quantidade) for r in reforcos] == [([0, 220, 0], 3)] * 2


def test_reforco_de_cima_na_viga_de_borda_tem_a_dobra():
    """Sem vizinha: o negativo de borda de −0,07 a 1,00; o reforço dobra 15 cm na viga (mínimo do escritório): [15, 127, 0]."""
    _n, cortadas, _av = fu.interromper([_continuidade(a=-0.07)], _painel(vizinha=""), FURO, C, _painel(vizinha=""))
    reforcos, _av = fu.reforcar(cortadas, _painel(vizinha=""), FURO, C, 30.0)
    assert [r.trechos for r in reforcos] == [[15, 127, 0]] * 2


def test_barra_que_acaba_na_face_do_furo_nao_e_reposta():
    """A barra de −1,00 a 1,70 em x só perde o cobrimento junto da face x = 1,70: [5, 268, 0], sem barra interrompida."""
    f = am.Faixa([(-1.0, 0.4), (1.70, 0.4)], (0.0, 0.16), (0.0, 0.64), 5, "x0", "x", "x")
    pos = am.PosicaoLaje(1, dm.NEGATIVA_CONTINUIDADE, dm.SUPERIOR, "x", 10.0, 0.12, [5, 270, 5], [f])
    novas, cortadas, _av = fu.interromper([pos], _painel(), FURO, C, _painel())
    assert cortadas == {} and [p.trechos for p in novas] == [[5, 268, 0]]


@pytest.mark.norma("NBR 6118", "20.2")
def test_faces_livres_so_tres():
    """U nas faces x = 1,70, x = 2,30 e y = 0,70; nenhum na face da viga. Barras das faces em x: de −0,07 (limite da viga) a
    0,70 + 2h + ℓb = 0,70 + 0,20 + 0,3336 = 1,2336 → 130,4 → C = 131."""
    pa = _painel()
    camadas = [dm.Camada(dm.POSITIVA_2D, d, dm.INFERIOR, bitola=10.0, espacamento=0.12) for d in ("x", "y")]
    lp = SimpleNamespace(painel=pa, dimensionamento=SimpleNamespace(camadas=camadas), armacao=None)
    posicoes, avisos = fu.faces_como_borda(lp, FURO, C, 30.0)
    us = [p.faixas[0].lado for p in posicoes if p.papel == am.PAPEL_U_BORDA_LIVRE]
    assert sorted(us) == ["x0", "x1", "y0"]
    assert {p.trechos[1] for p in posicoes if p.papel == am.PAPEL_BORDA_LIVRE and p.direcao == "y"} == {131}
    assert not [a for a in avisos if "limita" in a]


def _laje(furo):
    from estructo.modelo import elementos as el
    vigas = [el.Viga(n, b=0.20, h=0.50, pontos=p) for n, p in
             (("V1", [(0, 0), (4, 0)]), ("V2", [(0, 5), (4, 5)]), ("V3", [(0, 0), (0, 5)]), ("V4", [(4, 0), (4, 5)]))]
    x0, y0, x1, y1 = furo
    laje = el.Laje("L1", tipo="Maciça", contorno=[(0, 0), (4, 0), (4, 5), (0, 5)], espessura=0.10,
                   furos=[[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]])
    return SimpleNamespace(vigas=vigas, lajes=[laje]), laje


@pytest.mark.parametrize("y0", [0.10, 0.1004, 0.05, 0.0])
def test_painel_poe_o_furo_na_face_da_viga(y0):
    pav, laje = _laje((1.7, y0, 2.3, 0.7))
    p = pn.painel(None, pav, laje, lambda v: 0.03, furos=laje.furos, furo_na_viga=True)
    assert p.furos[0] == pytest.approx((1.7, 0.10, 2.3, 0.7)) and pn.lados_na_viga(p, p.furos[0]) == ("y0",)


@pytest.mark.parametrize("furo, motivo", [((1.7, 0.12, 2.3, 0.7), "menos de 5 cm"), ((1.7, -0.2, 2.3, 0.7), "fora da laje"),
                                          ((1.7, 0.0, 2.3, 0.10), "largura da viga")])
def test_painel_recusa_o_que_nao_e_caso(furo, motivo):
    pav, laje = _laje(furo)
    with pytest.raises(pn.ErroPainel, match=motivo):
        pn.painel(None, pav, laje, lambda v: 0.03, furos=laje.furos, furo_na_viga=True)


def test_pavimento_com_furo_na_viga_e_detalhado():
    """O CT-25d com o furo na viga V1: a laje sai detalhada, nenhuma barra atravessa o furo e o reforço repõe as cortadas."""
    from estructo.lajes import processamento as lpr
    from tests.test_laje_macica_furo import _ct25d
    proj, ed, cob = _ct25d()
    cob.lajes[0].furos = [[(1.7, 0.10), (2.3, 0.10), (2.3, 0.70), (1.7, 0.70)]]
    (lp,) = lpr.processar_pavimento(proj, ed, cob.id).lajes.values()
    assert lp.erro is None and lp.painel.furos[0] == pytest.approx(FURO)
    c = C
    for p in lp.armacao.posicoes:
        for f in p.faixas:
            k = 0 if (f.direcao or p.direcao) == "x" else 1
            a, b = sorted((f.eixo[0][k], f.eixo[-1][k]))
            if p.papel != am.PAPEL_U_BORDA_LIVRE and a < FURO[k + 2] - 1e-3 and b > FURO[k] + 1e-3:
                assert not [t for t in fu.posicoes_na_faixa(f) if FURO[1 - k] - c < t < FURO[3 - k] + c - 1e-3 and p.quantidade > 1], p
    reforcos = [p for p in lp.armacao.posicoes if p.papel == fu.PAPEL_REFORCO and p.face == dm.INFERIOR]
    assert sorted({p.direcao for p in reforcos}) == ["x", "y"]
    assert all(min(fu.posicoes_na_faixa(f)) > 0.70 for p in reforcos if p.direcao == "x" for f in p.faixas)


def test_reforco_de_cima_dobra_so_quando_acaba_na_viga():
    """Cortadas que já começavam na viga (o pedaço que o furo da vizinha deixou, de 0,00 a 1,00): dobra de 15 cm. As que começam no vão, a
    0,50 m: sem dobra, porque ali não há viga."""
    for a, trechos in ((0.0, [15, 120, 0]), (0.50, [0, 70, 0])):
        reforcos, _av = fu.reforcar({(dm.SUPERIOR, "y"): [(6, 10.0, a, 1.0)]}, _painel(), FURO, C, 30.0)
        assert [r.trechos for r in reforcos] == [trechos] * 2


def _girar(p, k):
    """O ponto da laje 4 × 4 depois de `k` quartos de volta em torno do centro (2; 2)."""
    x, y = p
    for _ in range(k):
        x, y = 4.0 - y, x
    return round(x, 6), round(y, 6)


@pytest.mark.parametrize("k, lado", [(0, "y0"), (1, "x1"), (2, "y1"), (3, "x0")])
def test_os_quatro_lados_dao_o_mesmo_aco(k, lado):
    """A laje quadrada girada de 90 em 90 graus: 5 ø 10 paralelos à viga do outro lado do furo e 3 ø 10 de cada lado perpendiculares."""
    a, b = _girar(FURO[:2], k), _girar(FURO[2:], k)
    furo = (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
    apoios = {ld: pn.Apoio(ld, "v", "V", 0.20, 0.03) for ld in pn.LADOS}
    pa = pn.Painel("L", "L1", 0.0, 0.0, 4.0, 4.0, 0.10, apoios, 2.0, (furo,))
    assert pn.lados_na_viga(pa, furo) == (lado,)
    # 31 barras a cada 12,267 cm em cada direção, simétrica em relação ao centro
    fx = am.Faixa([(-0.07, 2.0), (4.07, 2.0)], (2.0, 0.16), (2.0, 3.84), 31, "", "x", "x")
    fy = am.Faixa([(2.0, -0.07), (2.0, 4.07)], (0.16, 2.0), (3.84, 2.0), 31, "", "y", "y")
    pos = [am.PosicaoLaje(i, dm.POSITIVA_2D, dm.INFERIOR, d, 10.0, 0.12, [5, 414, 5], [f]) for i, (d, f) in
           enumerate((("x", fx), ("y", fy)), start=1)]
    _n, cortadas, _av = fu.interromper(pos, pa, furo, C, pa)
    reforcos, _av = fu.reforcar(cortadas, pa, furo, C, 30.0)
    paralela = "x" if lado[0] == "y" else "y"
    assert sorted(r.quantidade for r in reforcos if r.direcao == paralela) == [5]
    assert sorted((r.quantidade, r.trechos[1]) for r in reforcos if r.direcao != paralela) == [(3, 127)] * 2


def _cobertura_com_furo(contorno):
    """O CT-25d (laje isolada de 4 × 5 m, que tem armadura de canto) com um furo."""
    from estructo.lajes import processamento as lpr
    from tests.test_laje_macica_furo import _ct25d
    proj, ed, cob = _ct25d()
    x0, y0, x1, y1 = contorno
    cob.lajes[0].furos = [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]
    (lp,) = lpr.processar_pavimento(proj, ed, cob.id).lajes.values()
    assert lp.erro is None
    return lp


@pytest.mark.parametrize("contorno", [(3.1, 0.10, 3.9, 0.9), (0.5, 0.10, 1.1, 0.7)])
def test_armadura_de_canto_nao_atravessa_o_furo(contorno):
    from estructo.lajes import cantos as ct
    lp = _cobertura_com_furo(contorno)
    x0, y0, x1, y1 = contorno
    for p in lp.armacao.posicoes:
        if p.papel != ct.PAPEL_CANTO:
            continue
        for f in p.faixas:
            k = 0 if f.direcao == "x" else 1
            a, b = sorted((f.eixo[0][k], f.eixo[-1][k]))
            u0, u1, t0, t1 = (x0, x1, y0, y1) if k == 0 else (y0, y1, x0, x1)
            assert not (a < u1 - 1e-3 and b > u0 + 1e-3 and [t for t in fu.posicoes_na_faixa(f) if t0 < t < t1]), p
    ocupado = contorno[2] == 3.9
    assert any("o furo ocupa o canto" in a for a in lp.avisos) == ocupado


def test_nervurada_com_furo_na_vizinha_mantem_o_negativo_sobre_a_viga():
    """Regressão achada na revisão: sem `painel_do_furo`, o furo além da face da laje dona do negativo não conta como encostado. Negativo de
    −1,00 a 1,00 guardado na laje de baixo (y de −5 a 0), furo de cima em y = 0,70 a 1,30: o pedaço de −1,00 a 0,675 fica (168 cm)."""
    dona = replace(_painel(), y0=-5.0, y1=0.0, furos=())
    novas, cortadas, _av = fu.interromper([_continuidade()], dona, (1.70, 0.70, 2.30, 1.30), C)
    (toco,) = [p for p in novas if p.quantidade == 6]
    assert toco.trechos == [5, 168, 0] and cortadas[(dm.SUPERIOR, "y")] == [(6, 10.0, -1.0, 1.0)]
