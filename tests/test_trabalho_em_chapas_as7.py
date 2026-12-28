"""AS.7: dividir, juntar, dobrar, chanfrar e alongar furos das chapas de aço (pedido do Eng. Rodrigo de 25/12/2026, «como no Advance Steel»).

Oráculos: contas de geometria à mão. A dobra de 90° numa chapa de 8 mm com raio interno de 12 mm tem, na linha média, raio 16 e arco de
16 · π/2 = 25,1327 mm; das faces de fora ao começo do trecho plano são 12 + 8 = 20 mm. Os furos são os da NBR 8800:2024, Tabela 14.
"""
from __future__ import annotations

import json
import math
from dataclasses import replace

import pytest
from shapely.geometry import LineString, Point
from test_ajuste_de_pecas_met34 import achar, chapa
from test_macros_de_ligacao_met28 import fazer, g  # noqa: F401
from test_recorte_no_encontro_met34 import W310, barra, fechada

from estructo.aco import fabricacao as fb
from estructo.geometria import chapa_dobrada as cd
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import ajuste_de_pecas as aj
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import trabalho_em_chapas as tc
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario, para_texto

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
O = (20.0, 0.0, 10.0)
ARCO = 0.016 * math.pi / 2


def ret(a, b, x=0.0, y=0.0):
    return [(x, y), (x + a, y), (x + a, y + b), (x, y + b)]


def deitada(g, nome="C1", contorno=None, esp=8.0, origem=O, **mais):  # noqa: F811
    bordas = mais.pop("bordas", [])
    c = chapa(g, nome, origem, X, Y, contorno or ret(0.3, 0.2), esp, **mais)
    c.bordas = bordas
    return c


def caixa(g, c):  # noqa: F811
    """A do sólido, em mm a partir de O."""
    [s] = pa.solidos_da_chapa(g.e, c)
    assert fechada(s)
    return [round(1000 * (f(v[k] for v in s.vertices) - O[k]), 2) for f in (min, max) for k in range(3)]


def refazer(g, dif, *ids):  # noqa: F811
    """Executa, desfaz e refaz: o Ctrl+Z devolve o edifício igual."""
    antes = para_dicionario(g.projeto)["projeto"]["edificios"][0]
    g.h.executar(dif)
    depois = para_dicionario(g.projeto)["projeto"]["edificios"][0]
    g.h.desfazer()
    for campo in ps.CAMPOS:
        assert [{**x, "revisao": 0} for x in para_dicionario(g.projeto)["projeto"]["edificios"][0].get(campo, [])] == [{**x, "revisao": 0} for x in antes.get(campo, [])]
    g.h.refazer()
    assert para_dicionario(g.projeto)["projeto"]["edificios"][0]["chapas_metalicas"] == depois["chapas_metalicas"]
    return [achar(g, i) for i in ids]


# --- dobrar -------------------------------------------------------------------------------------------------------------
def test_aba_a_partir_da_borda(g):  # noqa: F811
    c = deitada(g)
    [c] = refazer(g, tc.criar_aba(g.e, c.id, 1, 0.100, 90.0, 12.0), c.id)
    # aberta: 300 + 25,1327 + (100 − 20)
    assert 1000 * c.medidas[0] == pytest.approx(405.1327, abs=1e-3) and 1000 * c.medidas[1] == pytest.approx(200.0)
    assert caixa(g, c) == [0.0, 0.0, -4.0, 320.0, 200.0, 96.0]
    assert ps.massa(g.e, ps.CHAPA, c) == pytest.approx(0.4051327 * 0.2 * 0.008 * 7850, rel=1e-6)
    assert len(pa.trechos_da_chapa(c)) == 2 + 6                                      # duas planas e o arco de 15° em 15°


def test_aba_por_dentro_da_medida_e_para_tras(g):  # noqa: F811
    c = deitada(g)
    [c] = refazer(g, tc.criar_aba(g.e, c.id, 1, 0.100, -90.0, 12.0, por_dentro=True), c.id)
    assert caixa(g, c) == [0.0, 0.0, -96.0, 300.0, 200.0, 4.0]
    assert 1000 * c.medidas[0] == pytest.approx(385.1327, abs=1e-3)


def test_aba_inclinada_com_recuo(g):  # noqa: F811
    c = deitada(g)
    [c] = refazer(g, tc.criar_aba(g.e, c.id, 1, 0.100, 45.0, 12.0, recuo=0.030), c.id)
    # quina: 20 · tan 22,5° = 8,2843; reta: 91,7157; por fora, a ponta sobe 91,7157 · sen 45° + 20 · (1 − cos 45°) = 70,711
    x, _y, z = (1000 * (a - o) for a, o in zip(c.ponto(max(p[0] for p in c.contorno), 0.1, -0.004), O))
    assert (x, z + 4.0) == pytest.approx((300 + 20 * math.sin(math.pi / 4) + 91.7157 * math.cos(math.pi / 4), 70.7107), abs=1e-3)
    ys = [p[1] for p in c.contorno if p[0] > 0.301]
    assert (min(ys), max(ys)) == pytest.approx((0.030, 0.170))


def test_dobrar_na_linha_e_a_caixa_de_quatro_abas(g):  # noqa: F811
    c = deitada(g)
    linha = tc.linha_por_pontos(c, (20.2, 0.0, 10.0), (20.2, 0.2, 10.0))
    [c] = refazer(g, tc.dobrar(g.e, c.id, linha, 90.0, 12.0), c.id)
    # o lado menor, de 100, sobe: a linha fica no meio do arco, e o plano acaba 12,566 antes dela
    fim = 200 - 1000 * ARCO / 2
    assert caixa(g, c) == [0.0, 0.0, -4.0, pytest.approx(fim + 20, abs=0.01), 200.0, pytest.approx(16 + 100 - 1000 * ARCO / 2, abs=0.01)]
    g.h.desfazer()
    [c] = refazer(g, tc.dobrar(g.e, c.id, linha, 90.0, 12.0, outro_lado=True), c.id)
    assert caixa(g, c)[3] == 300.0 and caixa(g, c)[5] > 180
    g.h.desfazer()
    for k_lado in range(4):
        # o lado de baixo já segue pela aba da direita: a nova fica só na parte plana clicada
        c = achar(g, c.id)
        n = len(c.contorno)
        meio = [(0.3, 0.1), (0.15, 0.0), (0.0, 0.1), (0.15, 0.2)][k_lado]
        lado = min(range(n), key=lambda k: LineString([c.contorno[k], c.contorno[(k + 1) % n]]).distance(Point(meio)))
        g.h.executar(tc.criar_aba(g.e, c.id, lado, 0.060, 90.0, 12.0, perto=meio))
    c = achar(g, c.id)
    assert len(c.dobras) == 4 and caixa(g, c) == [-20.0, -20.0, -4.0, 320.0, 220.0, 56.0]


def test_dobra_recusada_com_motivo(g):  # noqa: F811
    c = deitada(g)
    with pytest.raises(cm.ComandoRecusado, match="21 mm"):
        tc.criar_aba(g.e, c.id, 1, 0.015, 90.0, 12.0)
    with pytest.raises(cm.ComandoRecusado, match="borda"):
        tc.dobrar(g.e, c.id, ((0.295, 0.0), (0.295, 0.2)), 90.0, 12.0)
    g.h.executar(tc.dobrar(g.e, c.id, ((0.2, 0.0), (0.2, 0.2)), 90.0, 12.0))
    with pytest.raises(cm.ComandoRecusado, match="em cima da outra"):
        tc.dobrar(g.e, c.id, ((0.21, 0.0), (0.21, 0.2)), 90.0, 12.0)
    g.h.executar(tc.desdobrar(g.e, [c.id]))
    assert achar(g, c.id).contorno == ret(0.3, 0.2) and not achar(g, c.id).dobras


def test_dobrada_no_arquivo_espelhada_movida_e_no_contato(g):  # noqa: F811
    c = deitada(g)
    g.h.executar(tc.criar_aba(g.e, c.id, 1, 0.100, 90.0, 12.0))
    g.h.executar(tc.chanfrar_lados(g.e, [c.id], 45.0, 2.0, lados={c.id: [0]}))
    c = achar(g, c.id)
    volta = de_dicionario(json.loads(para_texto(g.projeto))).edificios[0].chapas_metalicas[0]
    assert (volta.contorno, volta.dobras, volta.bordas) == (c.contorno, c.dobras, c.bordas)
    # pelo plano y = 0 e pelo plano deitado: a peça é a refletida ponto a ponto
    pontos = [c.ponto(*p, z) for p in c.contorno for z in c.faixa]
    for plano, k in ((vt.VistaTrabalho("p", O, X, Z), 1), (vt.VistaTrabalho("p", O, X, Y), 2)):
        dif = aj.espelhar(g.e, [c.id], plano)
        [novo] = [e.objeto for e in dif.criados]
        ps._erros_da_chapa(novo)  # noqa: SLF001
        meus = [novo.ponto(*p, z) for p in novo.contorno for z in novo.faixa]
        for p in pontos:
            q = [2 * O[i] - a if i == k else a for i, a in enumerate(p)]
            assert min(math.dist(q, m) for m in meus) < 1e-6
        assert novo.bordas[0][3] == (ps.CHANFRO_NA_FRENTE if (novo.normal[2] > 0) == (k == 1) else ps.CHANFRO_ATRAS)
    # um perfil encostado na aba, por fora: x = 320 + meia largura do W 310 (82,5)
    b = barra(g, "L1", (O[0] + 0.320 + 0.0825, 0.1, 9.0), (O[0] + 0.320 + 0.0825, 0.1, 11.0), W310, math.pi / 2)
    corpo = pa.prismas(g.e, {b.id})
    menor = min(float((p @ corpo[0].R[:, 1:]).size) for p in corpo[0].faces[:1])
    assert menor > 0 and pa.folga(pa.trechos_da_chapa(c), corpo) <= pa.CONTATO


# --- dividir ------------------------------------------------------------------------------------------------------------
def test_dividir_com_folga_furos_e_soldas(g):  # noqa: F811
    b = barra(g, "L1", (20.0, 0.1, 10.0 + 0.004 + 0.155), (26.0, 0.1, 10.0 + 0.004 + 0.155), W310)
    c = deitada(g, contorno=ret(0.5, 0.2), furos=[(0.05, 0.05, 21.0), (0.45, 0.05, 21.0)])
    d = chapa(g, "C2", (20.45, 0.0, 9.996), X, Z, ret(0.04, 0.1, y=-0.1), 8.0)        # em pé, embaixo da ponta que vai sair
    g.e.soldas_metalicas += [ps.SoldaMetalica("S1", principal=b.id, secundarias=[c.id]), ps.SoldaMetalica("S2", principal=c.id, secundarias=[d.id])]
    linha = lambda c: tc.linha_por_pontos(c, (20.3, -1.0, 10.0), (20.3, 1.0, 10.0))  # noqa: E731
    dif = tc.dividir(g.e, [c.id], linha, 0.010)
    [c] = refazer(g, dif, c.id)
    [nova] = [x for x in g.e.chapas_metalicas if x.id not in (c.id, d.id)]
    assert nova.nome == "C3"
    assert [round(1000 * m, 3) for m in (*c.medidas, *nova.medidas)] == [295.0, 200.0, 200.0, 195.0]
    assert len(c.furos) == len(nova.furos) == 1 and nova.ponto(*nova.furos[0][:2]) == pytest.approx((20.45, 0.05, 10.0))
    por = {s.nome: s for s in g.e.soldas_metalicas}
    assert por["S1"].secundarias == [c.id, nova.id] and por["S2"].principal == nova.id        # cada uma com a parte que encosta
    with pytest.raises(cm.ComandoRecusado, match="furo"):
        tc.dividir(g.e, [c.id], lambda c: ((0.05, 0.0), (0.05, 0.2)))
    with pytest.raises(cm.ComandoRecusado, match="não corta"):
        tc.dividir(g.e, [c.id], lambda c: ((0.9, 0.0), (0.9, 0.2)))


def test_dividir_pela_vista_de_lado_e_pelo_scu(g):  # noqa: F811
    c = deitada(g)
    # olhando em y, a chapa aparece de topo: dois pontos numa vertical cortam em x = 20,1
    assert sorted(tc.linha_por_pontos(c, (20.1, 5.0, 9.0), (20.1, 5.0, 11.0), Y)) == [pytest.approx((0.1, 0.0)), pytest.approx((0.1, 0.2))]
    [c] = refazer(g, tc.dividir(g.e, [c.id], lambda c: tc.linha_do_plano(c, vt.VistaTrabalho("SCU", (20.1, 0.0, 0.0), Y, Z))), c.id)
    assert c.medidas == pytest.approx((0.2, 0.2))
    with pytest.raises(cm.ComandoRecusado, match="corre ao longo"):
        tc.linha_do_plano(c, vt.VistaTrabalho("SCU", O, X, Y))


def test_dividir_a_dobrada_deixa_cada_parte_no_lugar(g):  # noqa: F811
    c = deitada(g)
    g.h.executar(tc.criar_aba(g.e, c.id, 1, 0.100, 90.0, 12.0))
    inteira = achar(g, c.id)
    antes = {(round(p[0], 6), round(p[1], 6)): inteira.ponto(*p) for p in inteira.contorno}
    # pela aba, no trecho plano: a ponta solta é uma chapa plana em pé
    [c] = refazer(g, tc.dividir(g.e, [c.id], lambda c: ((0.36, 0.0), (0.36, 0.2))), c.id)
    nova = next(x for x in g.e.chapas_metalicas if x.id != c.id)
    assert len(c.dobras) == 1 and not nova.dobras and abs(nova.normal[0]) == pytest.approx(1.0)
    for x in (c, nova):
        for p in x.contorno:
            if (k := (round(p[0], 6), round(p[1], 6))) in antes:
                assert x.ponto(*p) == pytest.approx(antes[k], abs=1e-9)
    g.h.desfazer()
    # atravessando a dobra: as duas partes seguem dobradas
    [c] = refazer(g, tc.dividir(g.e, [c.id], lambda c: ((0.0, 0.08), (0.5, 0.08))), c.id)
    assert [len(x.dobras) for x in g.e.chapas_metalicas] == [1, 1]
    g.h.desfazer()
    with pytest.raises(cm.ComandoRecusado, match="em cima de uma dobra"):
        tc.dividir(g.e, [c.id], lambda c: ((0.305, 0.0), (0.305, 0.2)))


# --- juntar -------------------------------------------------------------------------------------------------------------
def test_juntar_no_plano_com_folga_e_virada(g):  # noqa: F811
    b = barra(g, "L1", (20.0, 0.1, 10.159), (26.0, 0.1, 10.159), W310)
    a = deitada(g, furos=[(0.05, 0.05, 21.0)], bordas=[(2, 45.0, 2.0, ps.CHANFRO_NA_FRENTE)])
    # a segunda desenhada por baixo (normal para baixo), a 2 mm da primeira, de 302 a 502 e de 0 a 200
    c = chapa(g, "C2", (20.502, 0.0, 10.0), (-1.0, 0.0, 0.0), Y, ret(0.2, 0.2), 8.0, furos=[(0.05, 0.05, 21.0)])
    c.bordas = [(2, 45.0, 2.0, ps.CHANFRO_ATRAS)]                                     # atrás dela é em cima, a frente da primeira
    g.e.soldas_metalicas += [ps.SoldaMetalica("S1", principal=b.id, secundarias=[a.id]), ps.SoldaMetalica("S2", principal=b.id, secundarias=[c.id]),
                             ps.SoldaMetalica("S3", principal=a.id, secundarias=[c.id])]
    [a] = refazer(g, tc.juntar(g.e, [a.id, c.id]), a.id)
    assert [x.id for x in g.e.chapas_metalicas] == [a.id] and a.nome == "C1"
    assert sorted(a.contorno) == [pytest.approx(p) for p in sorted(ret(0.502, 0.2))]
    assert sorted(a.furos) == [(0.05, 0.05, 21.0), (pytest.approx(0.452), 0.05, 21.0)]
    [(lado, *resto)] = a.bordas
    assert resto == [45.0, 2.0, ps.CHANFRO_NA_FRENTE] and {a.contorno[lado][1], a.contorno[(lado + 1) % 4][1]} == {0.2}
    assert [(s.nome, s.principal, s.secundarias) for s in g.e.soldas_metalicas] == [("S1", b.id, [a.id])]


def test_juntar_em_angulo_vira_chapa_dobrada(g):  # noqa: F811
    a = deitada(g)
    # em pé, com a linha média em x = 300, de z = 0 a 100, com um furo a 60 da ponta de baixo
    b = chapa(g, "C2", (20.3, 0.0, 10.0), Y, Z, ret(0.2, 0.1), 8.0, furos=[(0.05, 0.06, 21.0)])
    longe = [b.ponto(0.0, 0.1), b.ponto(0.2, 0.1)]
    furo = b.ponto(0.05, 0.06)
    [a] = refazer(g, tc.juntar(g.e, [a.id, b.id], 12.0), a.id)
    # da quina das linhas médias, 16 · tan 45° = 16 de cada lado: 284 + 25,1327 + 84
    assert 1000 * a.medidas[0] == pytest.approx(393.1327, abs=1e-3) and len(a.contorno) == 4
    pontos = [a.ponto(*p) for p in a.contorno]
    assert all(min(math.dist(p, q) for q in pontos) < 1e-6 for p in longe)
    [(x, y, _d)] = a.furos
    assert a.ponto(x, y) == pytest.approx(furo, abs=1e-6)
    assert caixa(g, a) == [0.0, 0.0, -4.0, 304.0, 200.0, 100.0]
    assert a.dobras[0][4:] == (pytest.approx(90.0), 12.0)


def test_juntar_recusa_o_que_nao_e_uma_peca(g):  # noqa: F811
    a, fina = deitada(g), deitada(g, "C2", ret(0.2, 0.2, x=0.3), 6.35)
    longe, alta = deitada(g, "C3", ret(0.2, 0.2, x=0.31)), deitada(g, "C4", origem=(20.0, 0.0, 10.1))
    for outra, motivo in ((fina, "espessura"), (longe, "não se encostam"), (alta, "mesmo plano")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            tc.juntar(g.e, [a.id, outra.id])


def test_dividir_e_juntar_devolve_a_mesma_chapa(g):  # noqa: F811
    c = deitada(g, contorno=[(0.0, 0.0), (0.3, 0.0), (0.3, 0.12), (0.2, 0.2), (0.0, 0.2)])
    antes = list(c.contorno)
    g.h.executar(tc.dividir(g.e, [c.id], lambda c: ((0.02, 0.0), (0.21, 0.2))))
    ids = [x.id for x in g.e.chapas_metalicas]
    [c] = refazer(g, tc.juntar(g.e, ids), c.id)
    assert sorted(c.contorno) == [pytest.approx(p, abs=1e-6) for p in sorted(antes)]


# --- contorno, cantos e chanfro de solda --------------------------------------------------------------------------------
def test_ampliar_e_encolher(g):  # noqa: F811
    c = deitada(g, bordas=[(1, 45.0, 2.0, ps.CHANFRO_NA_FRENTE)], furos=[(0.05, 0.05, 21.0)])
    [c] = refazer(g, tc.ampliar(g.e, [c.id], 0.010), c.id)
    assert sorted(c.contorno) == [pytest.approx(p) for p in sorted(ret(0.32, 0.22, -0.01, -0.01))] and c.furos == [(0.05, 0.05, 21.0)]
    assert (c.contorno[c.bordas[0][0]][0], c.contorno[(c.bordas[0][0] + 1) % 4][0]) == pytest.approx((0.31, 0.31))
    with pytest.raises(cm.ComandoRecusado, match="largura"):
        tc.ampliar(g.e, [c.id], -0.2)


@pytest.mark.parametrize("tipo, tirado, pontos", [(tc.RETO, 4 * 20 * 30 / 2, 8), (tc.ARREDONDADO, (4 - math.pi) * 400, 40), (tc.CONCAVO, math.pi * 400, 40)])
def test_cantos(g, tipo, tirado, pontos):  # noqa: F811
    c = deitada(g)
    [c] = refazer(g, tc.chanfrar_cantos(g.e, [c.id], tipo, 0.020, 0.030 if tipo == tc.RETO else None), c.id)
    assert len(c.contorno) == pontos
    assert 1e6 * c.area == pytest.approx(60000 - tirado, abs=0.006 * math.pi * 400)          # os arcos são de 10° em 10°
    g.h.desfazer()
    [c] = refazer(g, tc.chanfrar_cantos(g.e, [c.id], tipo, 0.020, cantos={c.id: [2]}), c.id)
    assert (0.0, 0.0) in c.contorno and (0.3, 0.2) not in c.contorno
    with pytest.raises(cm.ComandoRecusado, match="não cabe"):
        tc.chanfrar_cantos(g.e, [c.id], tipo, 0.150)


def test_chanfro_de_solda(g):  # noqa: F811
    c = deitada(g)
    # 45° com nariz de 2 numa chapa de 8: tira um triângulo de 6 × 6 ao longo de 200 mm
    [c] = refazer(g, tc.chanfrar_lados(g.e, [c.id], 45.0, 2.0, lados={c.id: [1]}), c.id)
    [s] = pa.solidos_da_chapa(g.e, c)
    assert fechada(s) and 1e9 * s.volume_exato == pytest.approx(300 * 200 * 8 - 6 * 6 / 2 * 200)
    em_cima = [v for v in s.vertices if abs(v[2] - 10.004) < 1e-9]
    assert max(v[0] for v in em_cima) == pytest.approx(20.294)
    # nos dois lados, 30°, nariz 2: dois triângulos de 3 × 3 · tan 30°
    [c] = refazer(g, tc.chanfrar_lados(g.e, [c.id], 30.0, 2.0, ps.CHANFRO_NOS_DOIS, lados={c.id: [1]}), c.id)
    [s] = pa.solidos_da_chapa(g.e, c)
    assert len(c.bordas) == 1 and 1e9 * s.volume_exato == pytest.approx(300 * 200 * 8 - 9 * math.tan(math.pi / 6) * 200)
    [c] = refazer(g, tc.chanfrar_lados(g.e, [c.id], tirar=True), c.id)
    assert c.bordas == []


# --- furos oblongos -----------------------------------------------------------------------------------------------------
def test_furos_oblongos_da_norma(g):  # noqa: F811
    c = deitada(g)
    f = ps.ParafusosMetalicos("PF1", lugares=[(20.05, 0.1, 10.0), (20.15, 0.1, 10.0)], direcao=(0.0, 0.0, -1.0), diametro='3/4"')
    g.e.parafusos_metalicos.append(f)
    [c] = refazer(g, tc.alongar_furos(g.e, [c.id], tc.POUCO_ALONGADO), c.id)
    # 3/4": 13/16 × 1 pol. = 20,6 × 25,4; com o furo-padrão de 21 do programa, 21 × 25
    assert c.oblongos == [(0.05, 0.1, 21.0, 25.0, 0.0), (0.15, 0.1, 21.0, 25.0, 0.0)] and pa.furos_da_chapa(g.e, c) == []
    # 13/16 × 1 7/8 pol. = 47,6; só no mais perto, em pé
    [c] = refazer(g, tc.alongar_furos(g.e, [c.id], tc.MUITO_ALONGADO, 90.0, perto={c.id: [(0.14, 0.1)]}), c.id)
    assert c.oblongos == [(0.05, 0.1, 21.0, 25.0, 0.0), (0.15, 0.1, 21.0, 47.0, 90.0)]
    [s] = pa.solidos_da_chapa(g.e, c)
    vazio = sum(math.pi * 21 ** 2 / 4 + 21 * (k - 21) for k in (25, 47))
    assert fechada(s) and 1e9 * s.volume_exato == pytest.approx(8 * (60000 - vazio), rel=1e-3)
    [c] = refazer(g, tc.alongar_furos(g.e, [c.id], tc.REDONDO), c.id)
    assert c.oblongos == [] and c.furos == [] and len(pa.furos_da_chapa(g.e, c)) == 2
    with pytest.raises(cm.ComandoRecusado, match="21 mm"):
        tc.alongar_furos(g.e, [c.id], tc.POR_MEDIDA, comprimento=20.0)


def test_parafuso_na_aba_abre_o_furo_na_chapa_aberta(g):  # noqa: F811
    c = deitada(g)
    g.h.executar(tc.criar_aba(g.e, c.id, 1, 0.100, 90.0, 12.0))
    # a aba vai de x = 312 a 320; o parafuso em x, a 50 da ponta de fora: z = 96 − 50 = 46
    g.e.parafusos_metalicos.append(ps.ParafusosMetalicos("PF1", lugares=[(20.316, 0.1, 10.046)], direcao=X))
    [(x, y, d)] = pa.furos_da_chapa(g.e, achar(g, c.id))
    assert (1000 * x, 1000 * y, d) == (pytest.approx(405.1327 - 50, abs=1e-3), pytest.approx(100.0), 21.0)
    assert not pa.furos_na_borda(g.e, achar(g, c.id))


def test_chapa_de_macro_muda_no_painel_dela(g):  # noqa: F811
    b = barra(g, "L1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), W310)
    [x] = fazer(g, lgm.ENRIJECEDORES, b)
    ident = next(i for i in x.criadas.values() if i in {c.id for c in g.e.chapas_metalicas})
    for fazer_isso in (lambda: tc.ampliar(g.e, [ident], 0.01), lambda: tc.criar_aba(g.e, ident, 0, 0.1), lambda: tc.chanfrar_lados(g.e, [ident])):
        with pytest.raises(cm.ComandoRecusado, match="painel dela"):
            fazer_isso()


def test_secao_da_dobrada():
    c = ps.ChapaMetalica(contorno=ret(0.3, 0.2), espessura=8.0, dobras=[(0.2, 0.2, 0.2, 0.0, 90.0, 12.0)])
    q = cd.aberta(c).secao()
    from shapely.geometry import Polygon
    p = Polygon(q)
    # área = desenvolvimento × espessura, menos o que as facetas de 15° deixam de fora
    assert p.is_valid and 1e6 * p.area == pytest.approx(300 * 8, rel=2e-3)


# --- a fabricação -------------------------------------------------------------------------------------------------------
def linha_cnc(g, c):  # noqa: F811
    from estructo.aplicacoes import exportar_cnc as xc
    f = fb.fabricacao(g.e)
    marca = f.chapas[f.formas_do_modelo[c.id]]
    return f, next(x for x in xc.linhas(g.e, f=f) if x.chapa and x.marca == marca)


def test_marca_das_dobradas_iguais_viradas_e_das_diferentes(g):  # noqa: F811
    """A mesma aba feita por qualquer dos lados, na chapa girada e na desenhada pela outra face é a mesma peça; a dobrada ao contrário, também,
    porque basta virar a peça. Outro raio ou outra altura dá outra marca."""
    casos = [deitada(g, "A1"), deitada(g, "A2", origem=(20.0, 1.0, 10.0)), chapa(g, "A3", (21.0, 0.0, 10.0), Y, (-1.0, 0.0, 0.0), ret(0.3, 0.2), 8.0),
             deitada(g, "A4", origem=(20.0, 2.0, 10.0)), deitada(g, "A5", origem=(20.0, 3.0, 10.0))]
    for c, lado, angulo, raio in zip(casos, (1, 3, 1, 1, 1), (90.0, 90.0, 90.0, -90.0, 90.0), (12.0, 12.0, 12.0, 12.0, 16.0)):
        g.h.executar(tc.criar_aba(g.e, c.id, lado, 0.100, angulo, raio))
    f = fb.fabricacao(g.e)
    marcas = [f.chapas[f.formas_do_modelo[c.id]] for c in casos]
    assert len(set(marcas[:4])) == 1 and marcas[4] != marcas[0]
    forma = f.formas_do_modelo[casos[0].id]
    assert (forma.largura, forma.altura) == (405.1, 200.0) and forma.peso == pytest.approx(405.1 * 200 * 8 * 7850e-9, rel=1e-6)
    # a seção: 320 (300 mais o raio e a espessura) por 100
    assert (max(p[0] for p in forma.dobra), max(p[1] for p in forma.dobra)) == (320.0, 100.0)
    # duas furadas no mesmo lugar da chapa aberta, uma com a aba para cima e outra para baixo, não são a mesma peça
    furadas = [deitada(g, "B1", origem=(20.0, 4.0, 10.0), furos=[(0.05, 0.05, 21.0)]), deitada(g, "B2", origem=(20.0, 5.0, 10.0), furos=[(0.05, 0.05, 21.0)])]
    for c, angulo in zip(furadas, (90.0, -90.0)):
        g.h.executar(tc.criar_aba(g.e, c.id, 1, 0.100, angulo, 12.0))
    f = fb.fabricacao(g.e)
    assert len({f.chapas[f.formas_do_modelo[c.id]] for c in furadas}) == 2


def test_a_chapa_simples_guarda_a_assinatura_da_marca(g):  # noqa: F811
    """As marcas fixas (AS.2) já guardadas não mudam: só a chapa trabalhada leva as dobras, os chanfros e os oblongos à assinatura."""
    from estructo.aco import numeracao as nu
    c = deitada(g, furos=[(0.05, 0.05, 21.0)])
    x = fb.fabricacao(g.e).formas_do_modelo[c.id]
    assert nu.da_chapa(x) == (x.prefixo, x.largura, x.altura, x.t, x.aco, x.furos, x.chanfros, x.contorno, x.dobra, x.vazios)
    g.h.executar(tc.chanfrar_lados(g.e, [c.id], 45.0, 2.0, lados={c.id: [0]}))
    y = fb.fabricacao(g.e).formas_do_modelo[c.id]
    assert nu.da_chapa(y)[:10] == nu.da_chapa(x)[:10] and nu.da_chapa(y) != nu.da_chapa(x)


def test_no_tekla_a_dobrada_nao_vai_e_o_aviso_diz(g):  # noqa: F811
    from estructo.tekla.enviar import edificio_para_tekla
    simples, dobrada, chanfrada = deitada(g, "S1"), deitada(g, "D1", origem=(20.0, 1.0, 10.0)), deitada(g, "H1", origem=(20.0, 2.0, 10.0))
    g.h.executar(tc.criar_aba(g.e, dobrada.id, 1, 0.100, 90.0, 12.0))
    g.h.executar(tc.chanfrar_lados(g.e, [chanfrada.id], 45.0, 2.0))
    envio = edificio_para_tekla(g.e)
    idos = {d["id"].split(":")[0] for d in envio["pecas"]}
    assert {simples.id, chanfrada.id} <= idos and dobrada.id not in idos
    assert any("dobradas" in a and "D1" in a for a in envio["avisos"]) and any("sem os chanfros" in a and "H1" in a for a in envio["avisos"])


def test_dobra_no_cnc(g):  # noqa: F811
    from estructo.aco import cnc_dstv as nc
    c = deitada(g, contorno=[(0.0, 0.0), (0.3, 0.0), (0.3, 0.2), (0.05, 0.2), (0.0, 0.15)])
    g.h.executar(tc.criar_aba(g.e, c.id, 1, 0.100, 90.0, 12.0, recuo=0.02))
    f, x = linha_cnc(g, c)
    assert x.peca is not None and not x.avisos and (x.peca.comprimento, x.peca.medidas[0]) == (405.1, 200.0)
    [d] = x.peca.dobras
    # a linha no meio do arco, 300 + 12,566 da borda de trás, na largura da aba (de 20 a 180), na posição que a marca escolheu
    assert [min(p, 405.1 - p) for p in (d.x1, d.x2)] == pytest.approx([405.1 - 312.6] * 2, abs=0.11) and sorted((d.y1, d.y2)) == [20.0, 180.0] and abs(d.angulo) == 90.0 and d.raio == 12.0
    assert "KA" in nc.escrever(x.peca).split("\n")


def test_chanfro_e_oblongo_no_cnc(g):  # noqa: F811
    c = deitada(g, furos=[(0.05, 0.05, 21.0)])
    g.h.executar(tc.chanfrar_lados(g.e, [c.id], 45.0, 2.0, lados={c.id: [1]}))
    g.h.executar(tc.alongar_furos(g.e, [c.id], tc.POR_MEDIDA, 0.0, 41.0))
    f, x = linha_cnc(g, achar(g, c.id))
    [furo] = x.peca.furos
    assert (furo.d, furo.alongado) == (21.0, 20.0) and furo.angulo in (0.0, 180.0)
    # 8 − 2 = 6 de fundo; pela frente começa a 2 da face de trás, e por trás, a 6
    com = [(p, q) for k in x.peca.contornos for p, q in zip(k.pontos, k.pontos[1:]) if any(p.chanfro)]
    [(p, q)] = com
    assert math.dist((p.x, p.y), (q.x, q.y)) == pytest.approx(200.0) and tuple(p.chanfro) in ((45.0, 2.0), (-45.0, 6.0))
    forma = f.formas_do_modelo[c.id]
    assert forma.area == pytest.approx(60000 - 20 * 21 - math.pi * 21 ** 2 / 4, rel=2e-4)
    # nos dois lados: 3 de cada
    g.h.executar(tc.chanfrar_lados(g.e, [c.id], 45.0, 2.0, face=ps.CHANFRO_NOS_DOIS, lados={c.id: [1]}))
    _f, x = linha_cnc(g, achar(g, c.id))
    assert [p.chanfro for k in x.peca.contornos for p in k.pontos if any(p.chanfro)] == [(45.0, 5.0, -45.0, 3.0)]


def test_chanfrada_e_plana_tem_marcas_diferentes_e_a_solta_vira_igual(g):  # noqa: F811
    a, b, c = (deitada(g, n, origem=(20.0, float(k), 10.0)) for k, n in enumerate(("A1", "A2", "A3")))
    g.h.executar(tc.chanfrar_lados(g.e, [a.id], 45.0, 2.0, ps.CHANFRO_NA_FRENTE, {a.id: [1]}))
    g.h.executar(tc.chanfrar_lados(g.e, [b.id], 45.0, 2.0, ps.CHANFRO_ATRAS, {b.id: [3]}))
    f = fb.fabricacao(g.e)
    ma, mb, mc = (f.chapas[f.formas_do_modelo[x.id]] for x in (a, b, c))
    assert ma == mb != mc


def test_dobrada_soldada_na_viga_entra_no_conjunto(g):  # noqa: F811
    b = barra(g, "L1", (20.0, 0.1, 10.0), (22.0, 0.1, 10.0), W310)
    topo = 10.0 + 0.310 / 2
    c = deitada(g, origem=(20.2, 0.0, topo + 0.004))
    g.h.executar(tc.criar_aba(g.e, c.id, 1, 0.100, 90.0, 12.0))
    g.e.soldas_metalicas.append(ps.SoldaMetalica("S1", principal=b.id, secundarias=[c.id]))
    f = fb.fabricacao(g.e)
    [m] = [m for m in f.marcas if b.id in m.elementos or any(getattr(x, "elemento_id", "") == b.id for x in m.pecas)]
    [(parte, forma)] = m.peca.geometria.chapas
    z = [p[2] for q in parte.faces for p in q]
    alto = max(max(p[j] for q in parte.faces for p in q) - min(p[j] for q in parte.faces for p in q) for j in (1, 2)
               if max(p[j] for q in parte.faces for p in q) - min(p[j] for q in parte.faces for p in q) < 150)
    assert z and alto == pytest.approx(100.0, abs=0.01) and forma.dobras and not any("não se encostam" in a for a in f.avisos)


def folha_da_chapa(g, c):  # noqa: F811
    from estructo.aplicacoes import metalica_conjuntos as mj
    from estructo.aplicacoes import metalica_desenho as md
    f = fb.fabricacao(g.e)
    nome = mj.nome_da_chapa(f.chapas[f.formas_do_modelo[c.id]])
    docs, _avisos = md.documentos(g.e, (), md.Escolha(desenhos=frozenset({nome})))
    return next(d for d in docs if d.nome == nome)


def textos_da_folha(d) -> list[str]:
    return [t for o in d.objetos for t in (getattr(o.primitiva or o.anotacao, "texto", "") or "").split("\n") if t]


def test_folha_da_dobrada(g):  # noqa: F811
    c = deitada(g, furos=[(0.05, 0.05, 21.0), (0.05, 0.15, 21.0)])
    g.h.executar(tc.criar_aba(g.e, c.id, 1, 0.100, 90.0, 12.0))
    g.h.executar(tc.alongar_furos(g.e, [c.id], tc.POR_MEDIDA, 0.0, 41.0))
    c = achar(g, c.id)
    lado = next(k for k, p in enumerate(c.contorno) if abs(p[0]) < 1e-9 and abs(c.contorno[(k + 1) % len(c.contorno)][0]) < 1e-9)
    g.h.executar(tc.chanfrar_lados(g.e, [c.id], 45.0, 2.0, lados={c.id: [lado]}))
    textos = textos_da_folha(folha_da_chapa(g, c))

    assert any("DOBRAR 90°" in t for t in textos) and "R12" in textos and any("2 obl. 21 × 41" in t for t in textos)
    assert any("(desenvolvida)" in t for t in textos) and any("CHANFRO 45°" in t for t in textos) and "nariz 2" in textos


def test_a_cota_para_antes_do_desenho(g):  # noqa: F811
    """Pedido do Eng. Rodrigo de 26/12/2026: nenhuma linha de cota encosta no contorno da chapa nem na seção da dobra."""
    from estructo.aplicacoes import metalica_conjuntos as mj
    from estructo.desenho import cotas_metalica as ct
    c = deitada(g, furos=[(0.05, 0.05, 21.0), (0.05, 0.15, 21.0)])
    g.h.executar(tc.criar_aba(g.e, c.id, 1, 0.100, 90.0, 12.0, 0.02, 0.02))
    d = folha_da_chapa(g, achar(g, c.id))
    linhas = [(o.nivel, LineString(o.primitiva.pontos + (o.primitiva.pontos[:1] if o.primitiva.fechada else [])))
              for o in d.objetos if o.primitiva is not None and len(o.primitiva.pontos) > 1]
    pecas = [q for nivel, q in linhas if nivel == mj.N_CHAPA]
    cotas = [q for nivel, q in linhas if nivel == mj.N_COTA]
    assert len(pecas) >= 2 and len(cotas) > 20
    assert min(p.distance(q) for p in pecas for q in cotas) == pytest.approx(ct.FOLGA_DA_CHAMADA_MM * d.escala / 1000, rel=0.01)


# --- pela IA ------------------------------------------------------------------------------------------------------------
def test_ferramentas_da_ia(g):  # noqa: F811
    from estructo.aplicacao import catalogo as cat

    def pedir(nome, **args):
        g.h.executar(cat.CATALOGO[nome].funcao(g.e, **args))
        return g.e.chapas_metalicas
    c = deitada(g, furos=[(0.05, 0.05, 21.0)])
    assert len(pedir("dividir_chapas", ids=[c.id], a=[20.2, 0.0, 10.0], b=[20.2, 0.2, 10.0])) == 2
    [c] = pedir("juntar_chapas", ids=[x.id for x in g.e.chapas_metalicas])
    pedir("ampliar_chapas", ids=[c.id], distancia=0.05)
    assert achar(g, c.id).medidas == pytest.approx((0.4, 0.3))
    pedir("chanfrar_cantos_da_chapa", ids=[c.id], medida=0.03)
    assert len(achar(g, c.id).contorno) == 8
    pedir("chanfrar_lados_da_chapa", ids=[c.id], lados=[0], face="Atrás")
    assert len(achar(g, c.id).bordas) == 1
    pedir("alongar_furos_da_chapa", ids=[c.id], tipo="Comprimento", comprimento=50.0)
    assert achar(g, c.id).oblongos[0][3] == 50.0
    pedir("dobrar_chapa", id=c.id, a=[20.2, 0.0, 10.0], b=[20.2, 0.2, 10.0], angulo=45.0)
    pedir("desdobrar_chapas", ids=[c.id])
    assert not achar(g, c.id).dobras
    outra = deitada(g, "C9", origem=(20.0, 3.0, 10.0))
    pedir("criar_aba_na_chapa", id=outra.id, lado=1, altura=0.1, recuo=0.02)
    assert len(achar(g, outra.id).dobras) == 1


# --- IFC e propriedades -------------------------------------------------------------------------------------------------
def test_dobrada_no_ifc_e_nas_propriedades(g, tmp_path):  # noqa: F811
    ifcopenshell = pytest.importorskip("ifcopenshell")
    import ifcopenshell.geom

    from estructo.bim.exportar_ifc import exportar_edificio
    from estructo_ui.janelas import elementos as jel
    c = deitada(g, furos=[(0.05, 0.05, 21.0)])
    g.h.executar(tc.criar_aba(g.e, c.id, 1, 0.100, 90.0, 12.0))
    g.h.executar(tc.alongar_furos(g.e, [c.id], tc.POR_MEDIDA, 0.0, 41.0))
    g.h.executar(tc.chanfrar_lados(g.e, [c.id], 45.0, 2.0, lados={c.id: [0]}))
    exportar_edificio(g.e, tmp_path / "a.ifc", g.projeto)
    m = ifcopenshell.open(str(tmp_path / "a.ifc"))
    [placa] = [x for x in m.by_type("IfcPlate") if x.Name == "C1"]
    opcoes = ifcopenshell.geom.settings()
    opcoes.set("use-world-coords", True)
    v = ifcopenshell.geom.create_shape(opcoes, placa).geometry.verts
    assert [1000 * (max(v[k::3]) - min(v[k::3])) for k in range(3)] == pytest.approx([320.0, 200.0, 100.0], abs=0.1)
    a = jel.AtributosChapaMetalica(achar(g, c.id), g.e)
    assert not a.retangular and (a.get("dobras"), a.get("bordas"), a.get("oblongos"), a.get("furos")) == \
        ("90° R12", "1 lado, 45°, nariz 2, frente", "1 de 21 × 41 mm", "1")
    titulos = {p.chave for p in jel.descricao_chapa_metalica([a]).propriedades}
    assert {"dobras", "bordas", "oblongos"} <= titulos and "dobras" not in {p.chave for p in jel.descricao_chapa_metalica(
        [jel.AtributosChapaMetalica(deitada(g, "C2"), g.e)]).propriedades}


def test_a_chapa_da_escada_e_a_grade_nao_se_trabalham():
    """AS.5: refazer a macro desfaria o trabalho; e a grade e a barra chata não se dobram como chapa."""
    from tests.test_escada_metalica_as5 import _com_viga, _escada
    _p, e = _com_viga()
    c = _escada(e)
    dela = next(x for x in e.chapas_metalicas if x.id in c.criadas.values())
    with pytest.raises(cm.ComandoRecusado, match=f"da macro {c.nome}"):
        tc.criar_aba(e, dela.id, 0, 0.05)
    solta = replace(dela, id="solta", grade=ps.GRADES[0])
    e.chapas_metalicas.append(solta)
    with pytest.raises(cm.ComandoRecusado, match="grade de piso"):
        tc.criar_aba(e, "solta", 0, 0.05)
    solta.grade, solta.barra = "", ps.nome_da_barra_chata(50.0, 6.35)
    with pytest.raises(cm.ComandoRecusado, match="barra chata"):
        tc.criar_aba(e, "solta", 0, 0.05)
