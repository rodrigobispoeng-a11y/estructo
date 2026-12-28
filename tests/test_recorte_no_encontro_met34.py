"""MET.34: recorte do perfil no encontro com outro (pedido do Eng. Rodrigo de 25/12/2026: «recortar no encontro com outro perfil»).

As medidas esperadas são contas de geometria à mão com as seções do catálogo, em mm: HP 250 × 62,0 (d 246, bf 256, tw 10,5, tf 10,7),
W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7) e W 200 × 15,0 (d 200, bf 100, tw 4,3, tf 5,2).
"""
from __future__ import annotations

import math

import pytest
from test_macros_de_ligacao_met28 import caixa, fazer, g, galpao  # noqa: F401

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.pecas_de_aco import prismas
from estructo.geometria.solidos import solidos_do_elemento
from estructo.geometria.solidos_metalicos import das_vigas
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm

W310, W200, HP = "W 310 × 38,7", "W 200 × 15,0", "HP 250 × 62,0"


def barra(g, nome, a, b, perfil=W200, angulo=0.0):  # noqa: F811
    x = bm.BarraMetalica(nome, inicio=a, fim=b, perfil=perfil, angulo=angulo)
    g.e.barras_metalicas.append(x)
    return x


def malha(g, peca):  # noqa: F811
    solidos = das_vigas(g.e, {peca.id})[peca.id] if isinstance(peca, el.Viga) else solidos_do_elemento(g.e, peca.id)
    return [v for s in solidos for v in s.vertices]


def fabricada(g, peca):  # noqa: F811
    m = fb.fabricacao(g.e)
    return next(p for x in (*m.vigas, *m.barras) for p in x.pecas if p.elemento_id == peca.id)


def fechada(solido) -> bool:
    """Cada aresta da malha é de dois triângulos, um em cada sentido."""
    lados = [(t[k], t[(k + 1) % 3]) for t in solido.triangulos for k in range(3)] if all(len(t) == 3 for t in solido.triangulos) else None
    return lados is None or sorted(lados) == sorted((b, a) for a, b in lados)


# --- reto ---------------------------------------------------------------------------------------------------------------
def test_barra_que_nao_chega_cresce_ate_a_alma_com_a_mesa_recortada(g):  # noqa: F811
    # a longarina em X com o topo no topo da outra: centro em 10,000; a que chega, W 200, com o topo nivelado: 10 + 0,155 − 0,100 = 10,055
    apoio = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    chega = barra(g, "T1", (23.0, 0.15, 10.055), (23.0, 4.0, 10.055))
    [x] = fazer(g, lgm.ENCONTRO, chega, apoio)
    assert x.pecas == [chega.id, apoio.id] and not x.criadas                     # corta-se a mais leve; nada de chapa
    ys = [v[1] for v in malha(g, chega)]
    assert min(ys) == pytest.approx(0.0029, abs=1e-6)                            # meia alma da outra
    # em cima: a mesa de 9,7 da outra mais a folga de 10, de 5 em 5: 20. O comprimento: 82,5 − 2,9 + 10 = 89,6, de 5 em 5: 90
    [(_i, a, b, v0, v1, _raio)] = x.recortes
    assert (round(1000 * v0, 1), round(1000 * v1, 1)) == (80.0, 100.0) and round(1000 * (b[1] - a[1]), 3) == 90.0
    topo = [v for v in malha(g, chega) if v[2] > 10.155 - 0.0199]
    assert min(v[1] for v in topo) == pytest.approx(0.0929, abs=1e-6)
    assert chega.inicio == (23.0, 0.15, 10.055)                                  # a linha do pórtico não muda
    s = solidos_do_elemento(g.e, chega.id)[0]
    assert fechada(s)
    # volume: a seção no comprimento inteiro menos a mesa (100 × 5,2) e a alma (4,3 × 14,8) recortadas em 90 mm
    from estructo.modelo.perfis_metalicos import contorno, perfil
    from estructo.geometria.poligonos import area
    assert s.volume_exato == pytest.approx(area(contorno(perfil(W200))) * (4.0 - 0.0029) - 0.09 * _faixa(W200, 0.08, 0.10), rel=1e-6)
    g.h.desfazer()
    assert min(v[1] for v in malha(g, chega)) == pytest.approx(0.15)


def test_recorte_da_barra_com_o_canto_arredondado(g):  # noqa: F811
    # MET.29g na barra: raio 10 mm em 8 cordas. A alma que fica no canto: r² − r² · 4 · sen(90°/8) = 100 − 78,036 = 21,964 mm², na alma de 4,3
    apoio = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    chega = barra(g, "T1", (23.0, 0.15, 10.055), (23.0, 4.0, 10.055))
    [x] = fazer(g, lgm.ENCONTRO, chega, apoio)
    vivo = solidos_do_elemento(g.e, chega.id)[0]
    x.recortes = [(*r[:5], 0.01) for r in x.recortes]
    redondo = solidos_do_elemento(g.e, chega.id)[0]
    assert fechada(redondo)
    assert redondo.volume_exato - vivo.volume_exato == pytest.approx(21.964e-6 * 0.0043, rel=1e-3)


def _faixa(nome, v0, v1) -> float:
    from shapely.geometry import Polygon, box
    from estructo.modelo.perfis_metalicos import contorno, perfil
    return Polygon(contorno(perfil(nome))).intersection(box(-1, v0, 1, v1)).area


def test_antes_das_mesas_e_folga(g):  # noqa: F811
    apoio = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    chega = barra(g, "T1", (23.0, 0.15, 10.0), (23.0, 4.0, 10.0))
    [x] = fazer(g, lgm.ENCONTRO, apoio, chega, onde=lgm.ANTES_DAS_MESAS, folga=5.0)
    assert not x.recortes and min(v[1] for v in malha(g, chega)) == pytest.approx(0.0825 + 0.005, abs=1e-6)
    # a W 200 centrada passa entre as mesas da W 310 (290,6 livres): na face, sem recorte nenhum
    g.h.executar(lgm.lancar(g.e, _com(x, onde=lgm.AUTOMATICO, folga=0.0)))
    [x] = g.e.ligacoes_metalicas
    assert not x.recortes and min(v[1] for v in malha(g, chega)) == pytest.approx(0.0029, abs=1e-6)


def _com(x, **valores):
    from dataclasses import replace
    return replace(x, parametros={**x.parametros, **valores})


def test_diagonal_no_angulo_da_face_e_no_esquadro(g):  # noqa: F811
    # o banzo em X na cota 10; a diagonal sobe a 45° e bate na mesa de cima: 10,155
    banzo = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    d = barra(g, "D9", (22.0, 0.0, 10.0), (24.0, 0.0, 12.0))
    [x] = fazer(g, lgm.ENCONTRO, banzo, d)
    pts = malha(g, d)
    embaixo = [v for v in pts if v[2] < 10.156]
    assert min(v[2] for v in pts) == pytest.approx(10.155) and len(embaixo) >= 12          # toda a ponta assenta na mesa
    # a altura de 200 cortada a 45° deita 200 × √2 na mesa
    assert max(v[0] for v in embaixo) - min(v[0] for v in embaixo) == pytest.approx(0.2 * math.sqrt(2), abs=1e-6)
    g.h.executar(lgm.lancar(g.e, _com(x, angulo=lgm.NO_ESQUADRO)))
    pts = malha(g, d)
    assert min(v[2] for v in pts) == pytest.approx(10.155)                                 # só a quina encosta
    assert len([v for v in pts if v[2] < 10.1551]) == 2


def test_no_pilar_que_corre_na_altura_da_peca(g):  # noqa: F811
    # chegando à alma do HP 250 (livre entre mesas: 246 − 21,4 = 224,6): a W 200 (bf 100) entra; na mesa, para na face dela
    p = barra(g, "P9", (20.0, 0.0, 0.0), (20.0, 0.0, 6.0), HP)
    na_alma = barra(g, "A9", (20.1, 0.0, 3.0), (24.0, 0.0, 3.0))
    na_mesa = barra(g, "M9", (20.0, 0.1, 3.0), (20.0, 4.0, 3.0))
    fazer(g, lgm.ENCONTRO, p, na_alma, na_mesa)
    assert min(v[0] for v in malha(g, na_alma)) == pytest.approx(20.00525, abs=1e-6)
    assert min(v[1] for v in malha(g, na_mesa)) == pytest.approx(0.123, abs=1e-6)


def test_viga_do_pavimento_chega_torta_na_outra(g):  # noqa: F811
    """V9 a 45° em planta na alma da V1: a ponta sai no ângulo da alma, no 3D, nos prismas e na fabricação."""
    g.mez.vigas.append(el.Viga(nome="V9", pontos=[(3.0, 0.0), (6.0, 3.0)], perfil=W200))
    v9 = g.mez.vigas[-1]
    v9.apoios = [g.v1.id]
    [x] = fazer(g, lgm.ENCONTRO, v9, g.v1)
    assert x.pecas[0] == v9.id
    ponta = sorted(v[1] for v in malha(g, v9))[:8]
    assert ponta == pytest.approx([0.0029] * 8, abs=1e-5)                                  # todos na face da alma
    q = next(q for q in prismas(g.e, {v9.id}))
    assert q.n0 is not None and abs(q.n0[0]) == pytest.approx(math.sqrt(0.5), abs=1e-6)
    c = fabricada(g, v9)
    n = c.pontas[0]
    assert abs(n[1] / n[0]) == pytest.approx(1.0, abs=1e-6) and not c.pontas[1]
    # a quina mais comprida passa 50 mm (meia mesa × tan 45°) do eixo
    assert c.s0 == pytest.approx(-50.0, abs=0.1)
    ss = sorted({round(p[0], 2) for f in cs.faces_do_perfil(c) for p in f})
    assert ss[0] == pytest.approx(-50.0, abs=0.1)
    # recorte: a mesa da V1 (82,5) mais a quina e a folga: 79,6 + 50/√2 + 10 = 125 → 125
    [(*_z, v0, v1, _raio)] = x.recortes
    assert v1 == pytest.approx(0.1) and x.recortes[0][0] == v9.id


# --- meia esquadria -------------------------------------------------------------------------------------------------------
def test_meia_esquadria_de_alturas_iguais_e_a_bissetriz(g):  # noqa: F811
    a = barra(g, "A1", (20.0, 0.0, 10.0), (24.0, 0.0, 10.0))
    b = barra(g, "B1", (24.0, 0.0, 10.0), (24.0, 0.0, 6.0), angulo=math.pi / 2)                  # a altura da seção no plano das duas
    [x] = fazer(g, lgm.ENCONTRO, a, b, forma=lgm.MEIA_ESQUADRIA)
    assert len(x.cortes) == 2 and not x.recortes
    pa, pb = malha(g, a), malha(g, b)
    # o canto de fora: 100 além do eixo nas duas direções; o de dentro, 100 aquém
    assert max(v[0] for v in pa) == pytest.approx(24.1) and max(v[2] for v in pb) == pytest.approx(10.1)
    no_plano = [v for v in pa if abs((v[0] - 24.0) - (v[2] - 10.0)) < 1e-6]
    assert len(no_plano) >= 12 and all(v[0] - 24.0 <= v[2] - 10.0 + 1e-6 for v in pa)
    assert all(v[0] - 24.0 >= v[2] - 10.0 - 1e-6 for v in pb)


def test_meia_esquadria_de_alturas_diferentes_vai_de_canto_a_canto(g):  # noqa: F811
    a = barra(g, "A1", (20.0, 0.0, 10.0), (24.0, 0.0, 10.0), W200)
    b = barra(g, "B1", (24.0, 0.0, 10.0), (24.0, 0.0, 6.0), W310)                # de pé, a altura da seção fica em Y e a mesa de 165 em X
    fazer(g, lgm.ENCONTRO, a, b, forma=lgm.MEIA_ESQUADRIA)
    pa = malha(g, a)
    cima = max(v[0] for v in pa if v[2] > 10.0999)
    baixo = max(v[0] for v in pa if v[2] < 9.9001)
    assert (cima, baixo) == (pytest.approx(24.0825), pytest.approx(23.9175))         # os cantos de fora e de dentro da B1


def test_meia_esquadria_de_vigas_do_pavimento(g):  # noqa: F811
    g.mez.vigas += [el.Viga(nome="V7", pontos=[(20.0, 20.0), (24.0, 20.0)], perfil=W200),
                    el.Viga(nome="V8", pontos=[(24.0, 20.0), (24.0, 24.0)], perfil=W200)]
    v7, v8 = g.mez.vigas[-2:]
    v7.apoios = [v8.id]                                                           # no 3D a V7 parava na alma da V8
    assert caixa(g, v7)[3] == pytest.approx(24.0 - 0.00215, abs=1e-5)
    fazer(g, lgm.ENCONTRO, v7, v8, forma=lgm.MEIA_ESQUADRIA)
    assert caixa(g, v7)[3] == pytest.approx(24.05, abs=1e-5) and caixa(g, v8)[1] == pytest.approx(19.95, abs=1e-5)
    c = fabricada(g, v7)
    assert c.comprimento == pytest.approx(4050.0, abs=0.2) and [bool(n) for n in c.pontas] == [False, True]


# --- segue a peça, recusa e arquivo -----------------------------------------------------------------------------------------
def test_o_recorte_segue_a_peca_e_sai_com_ela(g):  # noqa: F811
    apoio = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    chega = barra(g, "T1", (23.0, 0.15, 10.0), (23.0, 4.0, 10.0))
    fazer(g, lgm.ENCONTRO, chega, apoio)
    g.h.executar(lgm.ajustar_ligacoes(g.e, cm.alterar(g.e, apoio.id, perfil=HP)))
    assert min(v[1] for v in malha(g, chega)) == pytest.approx(0.00525, abs=1e-6)
    g.h.executar(cm.apagar(g.e, [apoio.id]))
    assert not g.e.ligacoes_metalicas and min(v[1] for v in malha(g, chega)) == pytest.approx(0.15)
    g.h.desfazer()
    assert len(g.e.ligacoes_metalicas) == 1


def test_recusas(g):  # noqa: F811
    a = barra(g, "A1", (20.0, 0.0, 10.0), (24.0, 0.0, 10.0))
    b = barra(g, "B1", (24.0, 0.0, 10.0), (28.0, 0.0, 10.0))
    longe = barra(g, "C1", (40.0, 0.0, 10.0), (44.0, 0.0, 10.0))

    def dá(pecas, **v):
        gl.gerar(g.e, lgm.LigacaoMetalica("X", lgm.ENCONTRO, [p.id for p in pecas], v))
    with pytest.raises(lgm.LigacaoInvalida, match="alinhadas"):
        dá((a, b), forma=lgm.MEIA_ESQUADRIA)
    with pytest.raises(lgm.LigacaoInvalida, match="não se encontram"):
        dá((a, longe), forma=lgm.MEIA_ESQUADRIA)
    with pytest.raises(lgm.LigacaoInvalida, match="nenhuma ponta"):
        dá((a, longe))
    with pytest.raises(lgm.LigacaoInvalida, match="pilar"):
        dá((g.p1, g.v1))


# --- a viga que passa do apoio (MET.42) ---------------------------------------------------------------------------------
def _que_passa(g, ate: float):  # noqa: F811
    g.mez.vigas.append(el.Viga(nome="V9", pontos=[(1.5, -3.0), (1.5, ate)], perfil=W200))
    v9 = g.mez.vigas[-1]
    v9.apoios = [g.v1.id]
    fazer(g, lgm.ENCONTRO, v9, g.v1)
    return v9, sorted((round(min(v[1] for v in s.vertices), 5), round(max(v[1] for v in s.vertices), 5)) for s in das_vigas(g.e, {v9.id})[v9.id])


def test_viga_que_atravessa_o_apoio_para_na_alma_dos_dois_lados(g):  # noqa: F811
    # a alma da V1 (W 310 × 38,7) tem 5,8 mm em volta de y = 0: cada lado para a 2,9 do eixo, e nada se perde além disso
    v9, trechos = _que_passa(g, 2.0)
    assert [t[1] for t in trechos if t[1] <= 0.0] == [pytest.approx(-0.0029)]
    assert [t[0] for t in trechos if t[0] >= 0.0] == [pytest.approx(0.0029)]
    assert (trechos[0][0], trechos[-1][1]) == (-3.0, 2.0)


@pytest.mark.parametrize("sobra, fica", [(0.05, False), (0.3, True)])
def test_a_sobra_curta_do_outro_lado_do_apoio_sai_junto(g, sobra, fica):  # noqa: F811
    _v9, trechos = _que_passa(g, sobra)
    assert trechos[0] == (-3.0, pytest.approx(-0.0029))
    assert (trechos[1:] == [(pytest.approx(0.0029), sobra)]) if fica else len(trechos) == 1
